"""The Stage base: the one place that calls a handler."""

from abc import ABC, abstractmethod
from collections import Counter
from typing import TYPE_CHECKING

from anyio import to_thread
from anyio.lowlevel import checkpoint_if_cancelled

from .._tracing import CallSpanInfo, run_in_call_span
from ._control import StageFailure

if TYPE_CHECKING:
    from collections.abc import Callable

    from opentelemetry.context import Context
    from opentelemetry.trace import Span, Tracer

    from .._handler import Handler, HandlerMethod
    from ._consumer import Consumer
    from ._control import RunControl
    from ._producer import Producer


class HandlerFailedError(Exception):
    """The signal that a handler call failed and that its failure was given to the run control.

    The run control keeps only the first failure of a run, and then cancels the bound scope.
    ``Stage._call`` raises the signal without a message, from the handler's exception.
    ``Stage.run`` catches it and returns.
    """


class Stage[HandlerT: Handler](ABC):
    """Base of the four stage classes: one step of a pipeline, with its handler.

    A subclass writes the loop of its role in ``_loop`` and calls its handler only through
    ``_call``. It reads its handler, the pipeline name, the tracer and the run control from the
    protected attributes of the base, and keeps the stream ends that its loop uses itself.
    """

    def __init__(
        self,
        handler: HandlerT,
        *,
        index: int,
        pipeline_name: str,
        tracer: Tracer,
        control: RunControl,
        consumer: Consumer | None,
        producer: Producer | None,
    ) -> None:
        """Keep the handler, the stage's 0-based index and what the stage runs with.

        Both stream ends are given: a stage without an end passes ``None`` for it, as the
        feeder stage does for its consumer and the collector stage for its producer. The base
        only closes the ends it got.
        """
        self._handler = handler
        self._index = index
        self._pipeline_name = pipeline_name
        self._tracer = tracer
        self._control = control
        self._stream_ends = tuple(end for end in (producer, consumer) if end is not None)
        self._call_counts: Counter[HandlerMethod] = Counter()

    async def run(self) -> None:
        """Run the stage's loop to its end, then close the stage's producer and consumer.

        The run returns when the loop ends, and also when a handler call of this stage failed.
        The failure was then given to the run control, which keeps only the first failure of a
        run and then cancels the bound scope. A cancellation and every other exception
        propagate. The stream ends are closed in each case.
        """
        try:
            await self._loop()
        except HandlerFailedError:
            return
        finally:
            for end in self._stream_ends:
                end.close()

    @abstractmethod
    async def _loop(self) -> None:
        """Run the loop of the stage's role until its input has ended."""

    async def _call[T](
        self,
        method: HandlerMethod,
        invoke: Callable[[], T],
        parent: Context,
        message_index: int | None,
        annotate: Callable[[Span, T], None] | None = None,
    ) -> T:
        """Call one handler method in a worker thread, inside its call span; return its result.

        ``invoke`` makes the call of ``method``. The call span is a child of the span of
        ``parent`` and carries ``message_index`` when there is one; ``annotate`` gets the span
        and the result before the span ends. No call starts when the run is already cancelled.
        A cancellation during the call does not stop the wait for the worker thread.

        When the call raises an ``Exception``, the failure goes to the run control and
        ``HandlerFailedError`` is raised from that exception.
        """
        await checkpoint_if_cancelled()
        info = CallSpanInfo(
            pipeline_name=self._pipeline_name,
            role=self._handler.role,
            handler_name=self._handler.name,
            description=self._handler.description,
            stage_index=self._index,
            method=method,
            call_index=self._call_counts[method],
            message_index=message_index,
        )
        self._call_counts[method] += 1
        try:
            return await to_thread.run_sync(
                run_in_call_span, self._tracer, info, parent, invoke, annotate
            )
        except Exception as error:
            self._control.fail(
                StageFailure(
                    pipeline_name=self._pipeline_name,
                    stage_index=self._index,
                    role=self._handler.role,
                    handler_name=self._handler.name,
                    method=method,
                    cause=error,
                )
            )
            raise HandlerFailedError from error
