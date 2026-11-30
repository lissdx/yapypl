"""Tests of the tracing configuration: the provider, the traces of a run, and privacy."""

from collections import Counter
from importlib.metadata import version
from typing import TYPE_CHECKING, NamedTuple

import anyio
import pytest
from opentelemetry import propagate, trace

from yapypl import Pipeline, PipelineRunError
from yapypl._core import LIBRARY_NAME
from yapypl._handler import HandlerMethod, HandlerRole
from yapypl._tracing import SpanAttribute, call_span_name, outer_span_name

from ._stage.harness import (
    APPLICATION_NAME,
    DEADLINE_SECONDS,
    PIPELINE_NAME,
    application_span,
    attribute,
    call_spans_of,
    context_of_finished,
    ids,
    outer_spans_of,
    parent_ids,
)
from .stubs import (
    ListCollector,
    ListFeeder,
    RaisingProcessor,
    RecordingCollector,
    RecordingFeeder,
    RecordingProcessor,
    RecordingSplitter,
    StubMessage,
    UpperProcessor,
    WordSplitter,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from opentelemetry.sdk.trace import ReadableSpan
    from opentelemetry.trace import SpanContext, TracerProvider
    from opentelemetry.util.types import Attributes

    from yapypl._handler import ProcessorHandler

    from .conftest import ProviderAndExporter

FEEDER_NAME = "questions"
SPLITTER_NAME = "words"
PROCESSOR_NAME = "upper"
COLLECTOR_NAME = "collect"
DESCRIPTION = "a handler of the tests"

# The handler names of the four stages of the tests, in stage order.
STAGE_NAMES = (FEEDER_NAME, SPLITTER_NAME, PROCESSOR_NAME, COLLECTOR_NAME)

# The input texts, their messages and their words. The words are marker texts: no name and no
# description of the tests holds one, so a marker in a span can only come from a message. They
# are made-up words, so that no file path in a recorded stack trace holds one either.
TEXTS = ("zqxvkjwp kvjqzxwm", "xwqkzvjf", "jzkxqvwb vqjwxkzd wkzjqxvg")
MESSAGES = tuple(StubMessage(text) for text in TEXTS)
WORDS = tuple(word for text in TEXTS for word in text.split())

# What the four stages make of MESSAGES: the parts of the splitter, and the result of the run.
PARTS = tuple(StubMessage(word) for word in WORDS)
RESULT = [StubMessage(word.upper()) for word in WORDS]

# The numbers of spans of one run of the four stages over MESSAGES, by span name. The feeder
# makes one more step than it gives messages, and the collector one more call, ``finish()``.
SPAN_COUNTS = {
    outer_span_name(PIPELINE_NAME): len(MESSAGES) + 1,
    call_span_name(HandlerRole.FEEDER, FEEDER_NAME): len(MESSAGES) + 1,
    call_span_name(HandlerRole.SPLITTER, SPLITTER_NAME): len(MESSAGES),
    call_span_name(HandlerRole.PROCESSOR, PROCESSOR_NAME): len(WORDS),
    call_span_name(HandlerRole.COLLECTOR, COLLECTOR_NAME): len(WORDS) + 1,
}

# The exception text of a failing handler call, and the index of the second call of a method.
ERROR_TEXT = "the handler failed"
SECOND_CALL = 1

# The parts that a recording splitter returns for every message, and the result that a recording
# collector returns.
RECORDED_PARTS = (StubMessage("left"), StubMessage("right"))
RECORDED_RESULT = object()


class Observed(NamedTuple):
    """What a run of recording stubs gave, and the span contexts that its handler calls saw."""

    result: object
    messages: list[StubMessage]
    span_contexts: list[SpanContext]


def four_stages(
    provider: TracerProvider | None,
    processor: ProcessorHandler[StubMessage, StubMessage] | None = None,
) -> Pipeline[list[StubMessage]]:
    """Return the four stages of the tests over MESSAGES, with a tracer provider or with none.

    A list feeder, a word splitter, an upper-case processor and a list collector, named as
    STAGE_NAMES names them. A given processor takes the place of the upper-case processor.
    """
    return (
        Pipeline(PIPELINE_NAME, tracer_provider=provider)
        .add_feeder(ListFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION))
        .add_splitter(WordSplitter(name=SPLITTER_NAME, description=DESCRIPTION))
        .add_processor(processor or UpperProcessor(name=PROCESSOR_NAME, description=DESCRIPTION))
        .add_collector(ListCollector(name=COLLECTOR_NAME, description=DESCRIPTION))
    )


def failing_processor(error: Exception) -> RaisingProcessor:
    """Return a processor for the four stages whose second ``handle()`` call raises the error."""
    return RaisingProcessor(SECOND_CALL, error, name=PROCESSOR_NAME, description=DESCRIPTION)


async def outcome_of(
    pipeline: Pipeline[list[StubMessage]],
) -> list[StubMessage] | PipelineRunError:
    """Run a pipeline within the deadline; return its result, or the error of a failed run."""
    with anyio.fail_after(DEADLINE_SECONDS):
        try:
            return await pipeline.run()
        except PipelineRunError as error:
            return error


async def run_recording_stages(provider: TracerProvider | None) -> Observed:
    """Run four stages of recording stubs, with a tracer provider or with none.

    Return the result of the run, the messages that the collector got, and the context of the
    span that was current in each handler call.
    """
    feeder = RecordingFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION)
    splitter = RecordingSplitter(RECORDED_PARTS, name=SPLITTER_NAME, description=DESCRIPTION)
    processor = RecordingProcessor(name=PROCESSOR_NAME, description=DESCRIPTION)
    collector = RecordingCollector(RECORDED_RESULT, name=COLLECTOR_NAME, description=DESCRIPTION)
    pipeline = (
        Pipeline(PIPELINE_NAME, tracer_provider=provider)
        .add_feeder(feeder)
        .add_splitter(splitter)
        .add_processor(processor)
        .add_collector(collector)
    )
    with anyio.fail_after(DEADLINE_SECONDS):
        result = await pipeline.run()
    span_contexts = [
        *feeder.produce_span_contexts,
        *feeder.step_span_contexts,
        *splitter.span_contexts,
        *processor.span_contexts,
        *collector.span_contexts,
    ]
    return Observed(result, collector.messages, span_contexts)


def scope_of(span: ReadableSpan) -> tuple[str, str | None]:
    """Return the name and the version of the instrumentation scope of a finished span."""
    scope = span.instrumentation_scope
    assert scope is not None
    return scope.name, scope.version


def attribute_texts(attributes: Attributes) -> Iterator[str]:
    """Yield the keys and the values of the attributes of a span or of an event, as texts."""
    for key, value in (attributes or {}).items():
        yield key
        yield str(value)


def texts_of(span: ReadableSpan) -> Iterator[str]:
    """Yield every text of a finished span: its name, its attributes, its events, its status."""
    yield span.name
    yield from attribute_texts(span.attributes)
    for event in span.events:
        yield event.name
        yield from attribute_texts(event.attributes)
    yield span.status.status_code.name
    if span.status.description is not None:
        yield span.status.description


@pytest.mark.anyio
async def test_a_run_inside_an_application_span_gives_each_message_and_finish_a_trace_of_its_own(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter

    with application_span(provider) as application, anyio.fail_after(DEADLINE_SECONDS):
        await four_stages(provider).run()
    spans = exporter.get_finished_spans()
    outers, calls = outer_spans_of(spans), call_spans_of(spans)
    (finish,) = [
        span
        for span in calls
        if attribute(span, SpanAttribute.HANDLER_METHOD) == HandlerMethod.FINISH
    ]
    message_calls = [span for span in calls if span is not finish]
    outer_ids = {
        attribute(outer, SpanAttribute.MESSAGE_INDEX): ids(context_of_finished(outer))
        for outer in outers
    }
    roots = [*outers, finish]

    # Every span is the application span, an outer span or a call span: no span covers the run.
    assert Counter(span.name for span in spans) == {**SPAN_COUNTS, APPLICATION_NAME: 1}
    assert len(spans) == len(outers) + len(calls) + 1
    assert all(attribute(span, SpanAttribute.PIPELINE_NAME) == PIPELINE_NAME for span in calls)
    assert {
        (attribute(span, SpanAttribute.HANDLER_NAME), attribute(span, SpanAttribute.STAGE_INDEX))
        for span in calls
    } == {(name, stage_index) for stage_index, name in enumerate(STAGE_NAMES)}
    # The feeder step, the split, and the processor and collector calls of each word of a message
    # are children of the outer span of that message; the last feeder step gives no message.
    assert Counter(attribute(span, SpanAttribute.MESSAGE_INDEX) for span in message_calls) == {
        **{index: 2 + 2 * len(text.split()) for index, text in enumerate(TEXTS)},
        len(TEXTS): 1,
    }
    assert all(
        parent_ids(span) == outer_ids[attribute(span, SpanAttribute.MESSAGE_INDEX)]
        for span in message_calls
    )
    assert all(span.parent is None for span in roots)
    assert len({context_of_finished(span).trace_id for span in roots}) == len(roots)
    assert application.get_span_context().trace_id not in {
        context_of_finished(span).trace_id for span in [*outers, *calls]
    }


@pytest.mark.anyio
async def test_a_pipeline_built_without_a_provider_uses_the_global_provider_of_the_time_of_run(
    span_exporter: ProviderAndExporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider, exporter = span_exporter
    pipeline = four_stages(None)

    # The global provider is replaced after the build, and for this test only: the function
    # that gives it is patched, and the real global provider is never set.
    monkeypatch.setattr(trace, trace.get_tracer_provider.__name__, lambda: provider)
    with anyio.fail_after(DEADLINE_SECONDS):
        await pipeline.run()
    spans = exporter.get_finished_spans()

    assert Counter(span.name for span in spans) == SPAN_COUNTS
    assert {scope_of(span) for span in spans} == {(LIBRARY_NAME, version(LIBRARY_NAME))}


@pytest.mark.anyio
async def test_a_pipeline_with_a_given_provider_uses_it_whatever_the_global_provider_is(
    span_exporter: ProviderAndExporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider, exporter = span_exporter
    monkeypatch.setattr(trace, trace.get_tracer_provider.__name__, trace.NoOpTracerProvider)

    with anyio.fail_after(DEADLINE_SECONDS):
        await four_stages(provider).run()
    spans = exporter.get_finished_spans()

    assert Counter(span.name for span in spans) == SPAN_COUNTS
    assert {scope_of(span) for span in spans} == {(LIBRARY_NAME, version(LIBRARY_NAME))}


@pytest.mark.anyio
async def test_without_an_sdk_provider_a_run_returns_the_same_result(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    # No SDK provider is set: the global provider is the API's own.
    assert isinstance(trace.get_tracer_provider(), trace.ProxyTracerProvider)

    without_sdk = await outcome_of(four_stages(None))
    with_sdk = await outcome_of(four_stages(provider))

    assert Counter(span.name for span in exporter.get_finished_spans()) == SPAN_COUNTS
    assert without_sdk == with_sdk == RESULT


@pytest.mark.anyio
async def test_without_an_sdk_provider_a_failed_run_raises_the_same_error(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    error = ValueError(ERROR_TEXT)
    # No SDK provider is set: the global provider is the API's own.
    assert isinstance(trace.get_tracer_provider(), trace.ProxyTracerProvider)

    without_sdk = await outcome_of(four_stages(None, failing_processor(error)))
    with_sdk = await outcome_of(four_stages(provider, failing_processor(error)))

    assert exporter.get_finished_spans() != ()
    assert isinstance(without_sdk, PipelineRunError)
    assert isinstance(with_sdk, PipelineRunError)
    assert type(without_sdk) is type(with_sdk)
    assert str(without_sdk) == str(with_sdk)
    assert without_sdk.__cause__ is with_sdk.__cause__ is error


@pytest.mark.anyio
async def test_without_an_sdk_provider_every_handler_call_sees_a_span_that_does_not_record(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, _ = span_exporter
    # No SDK provider is set: the global provider is the API's own.
    assert isinstance(trace.get_tracer_provider(), trace.ProxyTracerProvider)

    without_sdk = await run_recording_stages(None)
    with_sdk = await run_recording_stages(provider)

    assert without_sdk.result is with_sdk.result is RECORDED_RESULT
    assert without_sdk.messages == with_sdk.messages != []
    assert len(without_sdk.span_contexts) == len(with_sdk.span_contexts)
    # A span that records has a valid context; the no-op span of the API has none.
    assert all(context.is_valid for context in with_sdk.span_contexts)
    assert not any(context.is_valid for context in without_sdk.span_contexts)


@pytest.mark.anyio
@pytest.mark.parametrize("failing", [False, True])
@pytest.mark.parametrize("given", [False, True])
async def test_a_run_leaves_the_global_tracer_provider_and_the_global_propagator_as_they_were(
    span_exporter: ProviderAndExporter, given: bool, failing: bool
) -> None:
    provider, _ = span_exporter
    pipeline = four_stages(
        provider if given else None,
        failing_processor(ValueError(ERROR_TEXT)) if failing else None,
    )
    provider_before = trace.get_tracer_provider()
    propagator_before = propagate.get_global_textmap()

    outcome = await outcome_of(pipeline)

    assert isinstance(outcome, PipelineRunError) is failing
    assert trace.get_tracer_provider() is provider_before
    assert propagate.get_global_textmap() is propagator_before


@pytest.mark.anyio
@pytest.mark.parametrize("failing", [False, True])
async def test_no_finished_span_holds_a_message_a_part_or_the_result(
    span_exporter: ProviderAndExporter, failing: bool
) -> None:
    provider, exporter = span_exporter
    processor = failing_processor(ValueError(ERROR_TEXT)) if failing else None

    outcome = await outcome_of(four_stages(provider, processor))
    written = [text for span in exporter.get_finished_spans() for text in texts_of(span)]
    passed = [*MESSAGES, *PARTS, *RESULT]
    private = {
        *(message.text for message in passed),
        *(repr(message) for message in passed),
        repr(PARTS),
        repr(RESULT),
    }

    assert isinstance(outcome, PipelineRunError) is failing
    # The scan reads attributes and events: it finds a handler's description, and the exception
    # message of a failed call, which the library does record.
    assert DESCRIPTION in written
    assert any(ERROR_TEXT in text for text in written) is failing
    assert not [(text, kept) for text in written for kept in private if kept in text]
