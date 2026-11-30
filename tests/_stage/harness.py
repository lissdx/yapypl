"""Shared stage test support: streams, runs, waiting and finished spans."""

import traceback
from typing import TYPE_CHECKING, Any

import anyio
import pytest
from anyio import to_thread

from yapypl._stage import (
    CollectorStage,
    Consumer,
    Envelope,
    FeederStage,
    ProcessorStage,
    Producer,
    RunControl,
    SplitterStage,
)
from yapypl._stage._stage import Stage
from yapypl._tracing import SpanAttribute, carrier_of, end_outer_span, open_outer_span, tracer_for

from ..stubs import (
    BlockingCollector,
    BlockingFeeder,
    BlockingProcessor,
    StubMessage,
    UpperProcessor,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from contextlib import AbstractContextManager

    from anyio.streams.memory import MemoryObjectReceiveStream, MemoryObjectSendStream
    from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
    from opentelemetry.trace import Span, SpanContext

    from yapypl._handler import CollectorHandler, FeederHandler, ProcessorHandler, SplitterHandler

    from ..conftest import ProviderAndExporter

# The two ends of one stream of the tests.
type Stream = tuple[MemoryObjectSendStream[Envelope], MemoryObjectReceiveStream[Envelope]]

PIPELINE_NAME = "chat"
HANDLER_NAME = "upper"
HANDLER_DESCRIPTION = "turns a text into upper case"

# The position of the stage of the tests in its pipeline: a middle stage, after the feeder.
STAGE_INDEX = 1

# The buffer size of the streams of the tests: none, as between the stages of a pipeline.
BUFFER_SIZE = 0

# Input texts shared by stage tests; processor expectations stay with its tests.
TEXTS = ("first", "second", "third")

# The message indexes of the envelopes of the tests, in feed order. They are not the positions
# in the feed order, so that a call index cannot pass for a message index.
MESSAGE_INDEXES = (7, 3, 5)

# The longest time, in seconds, that a test waits for its stage; after it the test fails.
DEADLINE_SECONDS = 2.0

# The time, in seconds, between two looks at a condition that a test waits for.
POLL_SECONDS = 0.001

# The name of the tracer and of the span of the application, in the test with an application span.
APPLICATION_NAME = "application"


class IdleStage(Stage[UpperProcessor]):
    """A stage whose loop does nothing: what the Stage base does around the loop of a role."""

    async def _loop(self) -> None:
        """End at once."""


class StageRun:
    """One run of a stage, as a task in a cancel scope of its own: how the run ended.

    The run control of the stage is bound to that scope. A failure or a cancellation of the scope
    therefore stops the stage and not the test, which plays the two neighbouring stages.
    """

    def __init__(self, stage: Stage[Any], control: RunControl) -> None:
        """Bind the control to a new scope; the run has neither returned nor been cancelled yet."""
        self._stage = stage
        self.scope = anyio.CancelScope()
        control.bind(self.scope)
        self.returned = False
        self.cancelled = False

    async def run(self) -> None:
        """Run the stage in the scope; record that the run returned, or that it was cancelled."""
        with self.scope:
            try:
                await self._stage.run()
            except anyio.get_cancelled_exc_class():
                self.cancelled = True
                raise
            self.returned = True


class Harness:
    """A stage with its feeding and result streams; terminal stages use only the end they need.

    The test feeds the stage through ``feeding`` and takes what the stage sends on from
    ``receiving``. Neither stream has a buffer. ``control`` is the run control of the stage, and
    ``outer_contexts`` holds the contexts of the outer spans of the envelopes, in the order the
    envelopes were made.
    """

    def __init__(self, span_exporter: ProviderAndExporter, feed: Stream, results: Stream) -> None:
        """Keep the tracer provider with its exporter and the ends of the two streams."""
        self.provider, self._exporter = span_exporter
        self._tracer = tracer_for(self.provider)
        self._feed_send, self._feed_receive = feed
        self._result_send, self._result_receive = results
        self.control = RunControl(PIPELINE_NAME)
        self.feeding = Producer(self._feed_send)
        self.receiving = Consumer(self._result_receive)
        self.outer_contexts: list[SpanContext] = []

    def stage_of(self, handler: ProcessorHandler[Any, Any]) -> ProcessorStage:
        """Return the stage of a handler, between the two streams."""
        return ProcessorStage(
            handler,
            index=STAGE_INDEX,
            pipeline_name=PIPELINE_NAME,
            tracer=self._tracer,
            control=self.control,
            consumer=Consumer(self._feed_receive),
            producer=Producer(self._result_send),
        )

    def run_of(self, handler: ProcessorHandler[Any, Any]) -> StageRun:
        """Return a run of the stage of a handler, not started yet, with the control bound to it."""
        return StageRun(self.stage_of(handler), self.control)

    def feeder_run_of(self, handler: FeederHandler[Any]) -> StageRun:
        """Return an unstarted feeder run with the control bound to its cancel scope."""
        stage = FeederStage(
            handler,
            index=0,
            pipeline_name=PIPELINE_NAME,
            tracer=self._tracer,
            control=self.control,
            producer=Producer(self._result_send),
        )
        return StageRun(stage, self.control)

    def splitter_run_of(self, handler: SplitterHandler[Any, Any]) -> StageRun:
        """Return an unstarted splitter run between the streams, with its control bound."""
        stage = SplitterStage(
            handler,
            index=STAGE_INDEX,
            pipeline_name=PIPELINE_NAME,
            tracer=self._tracer,
            control=self.control,
            consumer=Consumer(self._feed_receive),
            producer=Producer(self._result_send),
        )
        return StageRun(stage, self.control)

    def collector_stage_of[ResultT](
        self, handler: CollectorHandler[Any, ResultT]
    ) -> CollectorStage[ResultT]:
        """Return a collector with only its input stream, exposing its retained result."""
        return CollectorStage(
            handler,
            index=STAGE_INDEX,
            pipeline_name=PIPELINE_NAME,
            tracer=self._tracer,
            control=self.control,
            consumer=Consumer(self._feed_receive),
        )

    def idle_stage(self, *, consumer: bool, producer: bool) -> IdleStage:
        """Return a stage whose loop does nothing, with only the stream ends that are asked for."""
        return IdleStage(
            UpperProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION),
            index=STAGE_INDEX,
            pipeline_name=PIPELINE_NAME,
            tracer=self._tracer,
            control=self.control,
            consumer=Consumer(self._feed_receive) if consumer else None,
            producer=Producer(self._result_send) if producer else None,
        )

    def envelopes(self, count: int) -> list[Envelope]:
        """Return the first envelopes of the tests, as the feeder stage makes them.

        Each envelope carries the carrier of a new outer span, which has ended.
        """
        envelopes: list[Envelope] = []
        for text, message_index in list(zip(TEXTS, MESSAGE_INDEXES, strict=True))[:count]:
            outer = open_outer_span(self._tracer, PIPELINE_NAME, message_index)
            envelopes.append(Envelope(StubMessage(text), carrier_of(outer), message_index))
            end_outer_span(outer)
            self.outer_contexts.append(outer.get_span_context())
        return envelopes

    def finished_spans(self) -> tuple[ReadableSpan, ...]:
        """Return every finished span, in the order the spans ended."""
        return self._exporter.get_finished_spans()

    def call_spans(self) -> list[ReadableSpan]:
        """Return the finished call spans, in the order they ended."""
        return call_spans_of(self.finished_spans())

    def outer_spans(self) -> list[ReadableSpan]:
        """Return finished outer spans in the order they ended."""
        return outer_spans_of(self.finished_spans())

    def stage_waits_to_receive(self) -> bool:
        """Tell whether the stage waits for an envelope of the feeding producer."""
        return bool(self._feed_send.statistics().tasks_waiting_receive)

    def a_send_to_the_stage_waits(self) -> bool:
        """Tell whether a send of the feeding producer waits until the stage takes its envelope."""
        return bool(self._feed_send.statistics().tasks_waiting_send)

    def stage_waits_to_send(self) -> bool:
        """Tell whether the stage waits until the receiving consumer takes its envelope."""
        return bool(self._result_receive.statistics().tasks_waiting_send)

    def stage_closed_its_consumer(self) -> bool:
        """Tell whether the receiving end of the feeding stream, the stage's consumer, is closed."""
        return not self._feed_send.statistics().open_receive_streams

    def stage_closed_its_producer(self) -> bool:
        """Tell whether the sending end of the result stream, the stage's producer, is closed."""
        return not self._result_receive.statistics().open_send_streams

    def stage_closed_its_ends(self) -> bool:
        """Tell whether the stage has closed both its consumer and its producer."""
        return self.stage_closed_its_consumer() and self.stage_closed_its_producer()


@pytest.fixture
def harness(span_exporter: ProviderAndExporter) -> Iterator[Harness]:
    """Yield the harness of one stage; close the four stream ends after the test."""
    feed_send, feed_receive = anyio.create_memory_object_stream[Envelope](BUFFER_SIZE)
    result_send, result_receive = anyio.create_memory_object_stream[Envelope](BUFFER_SIZE)
    with feed_send, feed_receive, result_send, result_receive:
        yield Harness(span_exporter, (feed_send, feed_receive), (result_send, result_receive))


async def feed_then_close(producer: Producer, envelopes: Iterable[Envelope]) -> None:
    """Send the envelopes in order, then close the producer."""
    for envelope in envelopes:
        await producer.send(envelope)
    producer.close()


async def run_stage_over(
    harness: Harness, run: StageRun, envelopes: Iterable[Envelope]
) -> list[Envelope]:
    """Run the stage until it ends, feeding it the envelopes; return what it sent on, in order.

    The feeding producer is closed after the last envelope. The receiving loop ends when the
    stage closes its producer.
    """
    received: list[Envelope] = []
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            tasks.start_soon(feed_then_close, harness.feeding, envelopes)
            async for envelope in harness.receiving:
                received.append(envelope)
    return received


async def until(condition: Callable[[], bool]) -> None:
    """Wait until a condition holds, looking again after each short sleep."""
    while not condition():
        await anyio.sleep(POLL_SECONDS)


async def entered(processor: BlockingProcessor | BlockingFeeder | BlockingCollector) -> bool:
    """Wait until a call of a blocking handler has started; tell whether one has.

    The wait is in a worker thread and ends after the deadline of the tests at the latest.
    """
    return await to_thread.run_sync(processor.entered.wait, DEADLINE_SECONDS)


def application_span(provider: TracerProvider) -> AbstractContextManager[Span]:
    """Start a span of the application through the provider, and make it current."""
    return provider.get_tracer(APPLICATION_NAME).start_as_current_span(APPLICATION_NAME)


def call_spans_of(spans: Iterable[ReadableSpan]) -> list[ReadableSpan]:
    """Return the call spans among finished spans, in the order of the spans.

    A call span is a span with a handler role.
    """
    return [
        span
        for span in spans
        if span.attributes is not None and SpanAttribute.HANDLER_ROLE in span.attributes
    ]


def outer_spans_of(spans: Iterable[ReadableSpan]) -> list[ReadableSpan]:
    """Return the outer spans among finished spans, in the order of the spans.

    An outer span is a span with a pipeline name and without a handler role.
    """
    return [
        span
        for span in spans
        if span.attributes is not None
        and SpanAttribute.PIPELINE_NAME in span.attributes
        and SpanAttribute.HANDLER_ROLE not in span.attributes
    ]


def context_of_finished(span: ReadableSpan) -> SpanContext:
    """Return the span context of a finished span."""
    context = span.get_span_context()
    assert context is not None
    return context


def attribute(span: ReadableSpan, key: SpanAttribute) -> object:
    """Return the value of an attribute of a finished span, or ``None`` when the span lacks it."""
    assert span.attributes is not None
    return span.attributes.get(key)


def ids(context: SpanContext) -> tuple[int, int]:
    """Return the trace id and the span id of a span context."""
    return context.trace_id, context.span_id


def parent_ids(span: ReadableSpan) -> tuple[int, int]:
    """Return the trace id and the span id of the parent of a finished span."""
    assert span.parent is not None
    return ids(span.parent)


def records_exception(span: ReadableSpan, error: Exception) -> bool:
    """Tell whether the one event of a span holds the type, message and stack trace of an error."""
    (event,) = span.events
    assert event.attributes is not None
    values = list(event.attributes.values())
    last_lines = "".join(traceback.format_exception_only(error))
    return (
        type(error).__name__ in values
        and str(error) in values
        and any(
            isinstance(value, str) and value.endswith(last_lines) and len(value) > len(last_lines)
            for value in values
        )
    )
