"""The pipeline: the builder rules, run() and the build-error templates."""

from enum import StrEnum
from typing import TYPE_CHECKING, Any, Self, cast

import anyio
from opentelemetry import trace

from ._core import error_message, quoted
from ._errors import PipelineBuildError, PipelineRunError
from ._handler import ProcessorHandler
from ._stage import (
    CollectorStage,
    Consumer,
    Envelope,
    FeederStage,
    ProcessorStage,
    Producer,
    RunControl,
    SplitterStage,
)
from ._tracing import tracer_for

if TYPE_CHECKING:
    from opentelemetry.trace import TracerProvider

    from ._handler import CollectorHandler, FeederHandler, Handler, SplitterHandler

# The buffer size of the stream between two neighbouring stages: none, so that a stage waits
# until the next stage takes its message.
_NO_BUFFER = 0


class BuildErrorText(StrEnum):
    """The texts of the build errors of a pipeline, each a template of ``str.format``.

    ``{p}`` is the quoted pipeline name, ``{role}`` the role of a handler and ``{h}`` the quoted
    name of that handler. A text names only the parts it needs.
    """

    EMPTY_PIPELINE_NAME = "the pipeline name is empty"
    ALREADY_STARTED = "pipeline {p}: a pipeline runs once; build a new one"
    FEEDER_NOT_FIRST = "pipeline {p}: the feeder must be the first stage"
    NO_FEEDER = "pipeline {p}: add a feeder before {role} {h}"
    AFTER_COLLECTOR = "pipeline {p}: the collector must be the last stage; cannot add {role} {h}"
    EMPTY_HANDLER_NAME = "pipeline {p}: a {role} has an empty name"
    EMPTY_DESCRIPTION = "pipeline {p}: {role} {h} has an empty description"
    DUPLICATE_HANDLER_NAME = "pipeline {p}: the handler name {h} is already used"
    INCOMPLETE = "pipeline {p}: cannot run without a feeder and a collector"


def _build_error(
    text: BuildErrorText, pipeline_name: str, handler: Handler | None = None
) -> PipelineBuildError:
    """Return the error of a broken build rule: its text, filled in, as an error message.

    The text gets the quoted pipeline name and, when the rule is about a handler, the role and
    the quoted name of that handler. A part that the text does not name is left out.
    """
    if handler is None:
        body = text.format(p=quoted(pipeline_name))
    else:
        body = text.format(p=quoted(pipeline_name), role=handler.role, h=quoted(handler.name))
    return PipelineBuildError(error_message(body))


class Pipeline[ResultT = object]:
    """A linear pipeline: one feeder, any number of processors and splitters, one collector.

    An application adds the handlers in stage order with the ``add_*`` methods, each of which
    returns the pipeline, and then runs the pipeline once with ``run()``. Every handler needs a
    name and a description that are not empty, and a name that no other handler of the pipeline
    has. A call that breaks a build rule raises ``PipelineBuildError`` and leaves the pipeline
    as it was.

    The message types of neighbouring stages are not checked against each other.
    """

    def __init__(self, name: str, *, tracer_provider: TracerProvider | None = None) -> None:
        """Create a pipeline without stages; the name must not be empty.

        The spans of the run go to ``tracer_provider``. Without one they go to the global tracer
        provider of OpenTelemetry, as it is when ``run()`` starts.
        """
        if not name:
            raise _build_error(BuildErrorText.EMPTY_PIPELINE_NAME, name)
        self._name = name
        self._tracer_provider = tracer_provider
        self._feeder: FeederHandler[Any] | None = None
        self._middle: list[ProcessorHandler[Any, Any] | SplitterHandler[Any, Any]] = []
        self._collector: CollectorHandler[Any, ResultT] | None = None
        self._started = False

    def add_feeder(self, handler: FeederHandler[Any]) -> Self:
        """Add the feeder, which must be the first stage; return the pipeline."""
        self._check_not_started()
        if self._feeder is not None:
            raise _build_error(BuildErrorText.FEEDER_NOT_FIRST, self._name)
        self._check_handler(handler)
        self._feeder = handler
        return self

    def add_processor(self, handler: ProcessorHandler[Any, Any]) -> Self:
        """Add a processor as the next stage, after the feeder; return the pipeline."""
        self._check_later_stage(handler)
        self._middle.append(handler)
        return self

    def add_splitter(self, handler: SplitterHandler[Any, Any]) -> Self:
        """Add a splitter as the next stage, after the feeder; return the pipeline."""
        self._check_later_stage(handler)
        self._middle.append(handler)
        return self

    def add_collector[NewResultT](
        self, handler: CollectorHandler[Any, NewResultT]
    ) -> Pipeline[NewResultT]:
        """Add the collector, which is the last stage; return the pipeline.

        The returned pipeline is the same object. Its type carries the type of the collector's
        result, which is the type of what ``run()`` returns.
        """
        self._check_later_stage(handler)
        pipeline = cast("Pipeline[NewResultT]", self)
        pipeline._collector = handler
        return pipeline

    async def run(self) -> ResultT:
        """Run the pipeline once; return what the collector's ``finish()`` returned.

        The stages run concurrently and pass the messages on through streams without a buffer.
        Every handler call runs in a worker thread, at most one at a time in each stage.

        A pipeline without a feeder or without a collector raises ``PipelineBuildError`` and
        can still be completed and run. A pipeline whose run has started raises it too.

        When a handler call raises an exception, the run stops: no new handler call starts, and
        ``finish()`` is not called unless it is the call that failed. ``run()`` then waits for
        the handler calls that are still running and raises one ``PipelineRunError`` for the
        first failure, with the handler's exception as its ``__cause__``.

        When the task that awaits ``run()`` is cancelled, the run stops in the same way, and the
        cancellation propagates.
        """
        self._check_not_started()
        feeder, collector = self._feeder, self._collector
        if feeder is None or collector is None:
            raise _build_error(BuildErrorText.INCOMPLETE, self._name)
        self._started = True

        # The tracer comes before the streams: nothing may fail between the creation of a stream
        # and the start of the stages that close its ends.
        provider = self._tracer_provider
        if provider is None:
            provider = trace.get_tracer_provider()
        tracer = tracer_for(provider)
        control = RunControl(self._name)

        # One stream for each pair of neighbouring stages: the stage at an index sends through
        # the producer at that index and receives through the consumer before it.
        streams = [
            anyio.create_memory_object_stream[Envelope](_NO_BUFFER)
            for _ in range(len(self._middle) + 1)
        ]
        producers = [Producer(send) for send, _ in streams]
        consumers = [Consumer(receive) for _, receive in streams]

        feeder_stage = FeederStage(
            feeder,
            index=0,
            pipeline_name=self._name,
            tracer=tracer,
            control=control,
            producer=producers[0],
        )
        middle_stages: list[ProcessorStage | SplitterStage] = []
        for index, handler in enumerate(self._middle, start=1):
            if isinstance(handler, ProcessorHandler):
                middle_stages.append(
                    ProcessorStage(
                        handler,
                        index=index,
                        pipeline_name=self._name,
                        tracer=tracer,
                        control=control,
                        consumer=consumers[index - 1],
                        producer=producers[index],
                    )
                )
            else:
                middle_stages.append(
                    SplitterStage(
                        handler,
                        index=index,
                        pipeline_name=self._name,
                        tracer=tracer,
                        control=control,
                        consumer=consumers[index - 1],
                        producer=producers[index],
                    )
                )
        collector_stage = CollectorStage(
            collector,
            index=len(self._middle) + 1,
            pipeline_name=self._name,
            tracer=tracer,
            control=control,
            consumer=consumers[-1],
        )

        # The first failure cancels the scope of the task group. The failed stage returns, and
        # the other stages end with the cancellation, so the task group raises nothing. A
        # cancellation from outside propagates out of the task group.
        async with anyio.create_task_group() as tasks:
            control.bind(tasks.cancel_scope)
            for stage in (feeder_stage, *middle_stages, collector_stage):
                tasks.start_soon(stage.run)

        failure = control.failure
        if failure is not None:
            raise PipelineRunError(failure.description) from failure.cause
        return collector_stage.result

    def _check_not_started(self) -> None:
        """Raise the build error of a pipeline whose run has started: a pipeline runs once."""
        if self._started:
            raise _build_error(BuildErrorText.ALREADY_STARTED, self._name)

    def _check_later_stage(self, handler: Handler) -> None:
        """Raise the build error of a processor, splitter or collector that cannot be added.

        The rules are checked in this order: the run has not started, the pipeline has a feeder,
        it has no collector yet, and the handler passes its own rules.
        """
        self._check_not_started()
        if self._feeder is None:
            raise _build_error(BuildErrorText.NO_FEEDER, self._name, handler)
        if self._collector is not None:
            raise _build_error(BuildErrorText.AFTER_COLLECTOR, self._name, handler)
        self._check_handler(handler)

    def _check_handler(self, handler: Handler) -> None:
        """Raise the build error of a handler's own rules, checked in this order.

        The name is not empty, the description is not empty, and no handler of the pipeline has
        the same name. Nothing is trimmed: only the empty string is empty.
        """
        if not handler.name:
            raise _build_error(BuildErrorText.EMPTY_HANDLER_NAME, self._name, handler)
        if not handler.description:
            raise _build_error(BuildErrorText.EMPTY_DESCRIPTION, self._name, handler)
        # A handler is checked only while the pipeline has no collector, so these are all the
        # handlers of the pipeline so far.
        added = (self._feeder, *self._middle)
        if any(other is not None and other.name == handler.name for other in added):
            raise _build_error(BuildErrorText.DUPLICATE_HANDLER_NAME, self._name, handler)
