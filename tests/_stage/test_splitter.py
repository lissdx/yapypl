"""Tests of ordered splits, worker materialization, failures and the message's trace identity."""

import threading
import time
from collections import Counter
from unittest.mock import Mock

import anyio
import pytest
from opentelemetry.trace import SpanKind, StatusCode

from yapypl._handler import HandlerMethod, HandlerRole
from yapypl._pipeline import _NO_BUFFER
from yapypl._stage import Consumer, Envelope, ProcessorStage, Producer, StageFailure
from yapypl._tracing import (
    SpanAttribute,
    call_span_name,
    carrier_of,
    end_outer_span,
    open_outer_span,
    outer_span_name,
    tracer_for,
)

from ..stubs import (
    RaisingSplitter,
    RecordingParts,
    RecordingProcessor,
    RecordingSplitter,
    StubMessage,
    WordSplitter,
)
from .harness import (
    APPLICATION_NAME,
    DEADLINE_SECONDS,
    HANDLER_DESCRIPTION,
    HANDLER_NAME,
    MESSAGE_INDEXES,
    PIPELINE_NAME,
    STAGE_INDEX,
    Harness,
    application_span,
    attribute,
    context_of_finished,
    feed_then_close,
    ids,
    parent_ids,
    records_exception,
    run_stage_over,
    until,
)
from .harness import (
    harness as harness,
)

SPLITTER_NAME = "words"
SPLITTER_DESCRIPTION = "splits a text into words"
ERROR_TEXT = "the split failed"
PARTS = (StubMessage("red"), StubMessage("blue"))


@pytest.mark.anyio
async def test_parts_keep_the_returned_order_carrier_and_index_and_empty_splits_continue(
    harness: Harness,
) -> None:
    splitter = WordSplitter(name=SPLITTER_NAME, description=SPLITTER_DESCRIPTION)
    run = harness.splitter_run_of(splitter)
    groups = (PARTS, (), (StubMessage("green"), StubMessage("gold"), StubMessage("white")))
    envelopes = [
        envelope.with_message(StubMessage(" ".join(part.text for part in parts)))
        for envelope, parts in zip(harness.envelopes(len(groups)), groups, strict=True)
    ]

    received = await run_stage_over(harness, run, envelopes)
    expected_sources = [
        envelope for envelope, parts in zip(envelopes, groups, strict=True) for _ in parts
    ]
    spans = harness.call_spans()

    assert run.returned
    assert not run.cancelled
    assert harness.control.failure is None
    assert harness.stage_closed_its_ends()
    assert [envelope.message for envelope in received] == [
        part for parts in groups for part in parts
    ]
    assert all(
        got.carrier is fed.carrier for got, fed in zip(received, expected_sources, strict=True)
    )
    assert [envelope.message_index for envelope in received] == [
        envelope.message_index for envelope in expected_sources
    ]
    assert [span.name for span in spans] == [call_span_name(splitter.role, splitter.name)] * len(
        envelopes
    )
    assert all(span.kind is SpanKind.INTERNAL for span in spans)
    assert all(span.status.status_code is StatusCode.UNSET and not span.events for span in spans)
    assert [parent_ids(span) for span in spans] == [ids(outer) for outer in harness.outer_contexts]
    assert [span.attributes for span in spans] == [
        {
            SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
            SpanAttribute.HANDLER_ROLE: HandlerRole.SPLITTER,
            SpanAttribute.HANDLER_NAME: SPLITTER_NAME,
            SpanAttribute.HANDLER_DESCRIPTION: SPLITTER_DESCRIPTION,
            SpanAttribute.STAGE_INDEX: STAGE_INDEX,
            SpanAttribute.HANDLER_METHOD: HandlerMethod.HANDLE,
            SpanAttribute.CALL_INDEX: call_index,
            SpanAttribute.MESSAGE_INDEX: envelope.message_index,
            SpanAttribute.SPLITTER_PARTS: len(parts),
        }
        for call_index, (envelope, parts) in enumerate(zip(envelopes, groups, strict=True))
    ]


@pytest.mark.anyio
async def test_closed_input_without_messages_makes_no_call_and_closes_both_ends(
    harness: Harness,
) -> None:
    splitter = RecordingSplitter(PARTS, name=SPLITTER_NAME, description=SPLITTER_DESCRIPTION)
    run = harness.splitter_run_of(splitter)

    received = await run_stage_over(harness, run, [])

    assert received == []
    assert run.returned
    assert splitter.thread_idents == []
    assert harness.finished_spans() == ()
    assert harness.stage_closed_its_ends()


@pytest.mark.anyio
async def test_handling_and_materialization_share_a_worker_call_span_that_ends_before_sending(
    harness: Harness,
) -> None:
    parts = RecordingParts(PARTS)
    splitter = RecordingSplitter(parts, name=SPLITTER_NAME, description=SPLITTER_DESCRIPTION)
    run = harness.splitter_run_of(splitter)
    (envelope,) = harness.envelopes(1)
    received: list[Envelope] = []

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await anyio.wait_all_tasks_blocked()
            assert harness.stage_waits_to_receive()
            waiting_to_receive = time.time_ns()

            await harness.feeding.send(envelope)
            harness.feeding.close()
            await until(harness.stage_waits_to_send)
            waiting_to_send = time.time_ns()
            (span,) = harness.call_spans()

            assert not run.returned
            assert parts.thread_idents == splitter.thread_idents
            (thread_ident,) = parts.thread_idents
            assert thread_ident != threading.get_ident()
            assert parts.span_contexts == splitter.span_contexts == [context_of_finished(span)]
            assert attribute(span, SpanAttribute.SPLITTER_PARTS) == len(PARTS)
            assert span.start_time is not None and span.end_time is not None
            assert waiting_to_receive <= span.start_time <= span.end_time <= waiting_to_send

            async for sent_on in harness.receiving:
                received.append(sent_on)

    assert run.returned
    assert [envelope.message for envelope in received] == list(PARTS)
    assert all(envelope.message is part for envelope, part in zip(received, PARTS, strict=True))


@pytest.mark.anyio
async def test_cancelling_a_partial_split_discards_pending_parts_and_keeps_the_next_call_waiting(
    harness: Harness,
) -> None:
    parts = RecordingParts(PARTS)
    splitter = RecordingSplitter(parts, name=SPLITTER_NAME, description=SPLITTER_DESCRIPTION)
    run = harness.splitter_run_of(splitter)
    first, second = harness.envelopes(2)
    remaining: list[Envelope] = []

    async def feed_second() -> None:
        """Wait for the cancelled stage to close its consumer, then close the test producer."""
        try:
            with pytest.raises(anyio.BrokenResourceError):
                await harness.feeding.send(second)
        finally:
            harness.feeding.close()

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await harness.feeding.send(first)
            received = await anext(aiter(harness.receiving))
            assert received.message is PARTS[0]
            await until(harness.stage_waits_to_send)

            tasks.start_soon(feed_second)
            await anyio.wait_all_tasks_blocked()
            assert harness.stage_waits_to_send()
            assert harness.a_send_to_the_stage_waits()
            assert len(splitter.thread_idents) == len(parts.thread_idents) == 1
            assert len(harness.call_spans()) == 1

            run.scope.cancel()
            remaining = [envelope async for envelope in harness.receiving]

    assert remaining == []
    assert run.cancelled and not run.returned
    assert len(splitter.thread_idents) == len(parts.thread_idents) == 1
    assert len(harness.call_spans()) == 1
    assert harness.control.failure is None
    assert harness.stage_closed_its_ends()


@pytest.mark.anyio
@pytest.mark.parametrize("during_materialization", [False, True])
async def test_a_failed_split_sends_no_parts_records_the_failure_and_closes_both_ends(
    harness: Harness, during_materialization: bool
) -> None:
    error = ValueError(ERROR_TEXT)
    parts = RecordingParts(PARTS, error)
    splitter = (
        RecordingSplitter(parts, name=SPLITTER_NAME, description=SPLITTER_DESCRIPTION)
        if during_materialization
        else RaisingSplitter(0, error, name=SPLITTER_NAME, description=SPLITTER_DESCRIPTION)
    )
    run = harness.splitter_run_of(splitter)

    received = await run_stage_over(harness, run, harness.envelopes(1))
    (span,) = harness.call_spans()
    failure = harness.control.failure

    assert received == []
    assert run.returned and not run.cancelled
    assert run.scope.cancel_called
    assert harness.stage_closed_its_ends()
    assert span.status.status_code is StatusCode.ERROR
    assert records_exception(span, error)
    assert attribute(span, SpanAttribute.SPLITTER_PARTS) is None
    assert failure == StageFailure(
        pipeline_name=PIPELINE_NAME,
        stage_index=STAGE_INDEX,
        role=HandlerRole.SPLITTER,
        handler_name=SPLITTER_NAME,
        method=HandlerMethod.HANDLE,
        cause=error,
    )
    assert failure is not None and failure.cause is error
    if during_materialization:
        assert parts.span_contexts == [context_of_finished(span)]
        (thread_ident,) = parts.thread_idents
        assert thread_ident != threading.get_ident()


@pytest.mark.anyio
async def test_interleaved_messages_keep_sibling_call_parents_and_independent_stage_call_indexes(
    harness: Harness,
) -> None:
    splitter = WordSplitter(name=SPLITTER_NAME, description=SPLITTER_DESCRIPTION)
    processor = RecordingProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.splitter_run_of(splitter)
    first, second = harness.envelopes(2)
    texts = ("red blue", "green", "gold", "white black")
    envelopes = [
        envelope.with_message(StubMessage(text))
        for envelope, text in zip((first, second, first, second), texts, strict=True)
    ]
    expected_sources = [
        envelope for envelope, text in zip(envelopes, texts, strict=True) for _ in text.split()
    ]
    received: list[Envelope] = []
    send, receive = anyio.create_memory_object_stream[Envelope](_NO_BUFFER)
    with send, receive, application_span(harness.provider) as application:
        processor_stage = ProcessorStage(
            processor,
            index=STAGE_INDEX + 1,
            pipeline_name=PIPELINE_NAME,
            tracer=tracer_for(harness.provider),
            control=harness.control,
            consumer=harness.receiving,
            producer=Producer(send),
        )
        with anyio.fail_after(DEADLINE_SECONDS):
            async with anyio.create_task_group() as tasks:
                harness.control.bind(tasks.cancel_scope)
                tasks.start_soon(run.run)
                tasks.start_soon(processor_stage.run)
                tasks.start_soon(feed_then_close, harness.feeding, envelopes)
                async for envelope in Consumer(receive):
                    received.append(envelope)

    assert run.returned
    assert harness.control.failure is None
    assert [envelope.message for envelope in received] == [
        StubMessage(word.upper()) for text in texts for word in text.split()
    ]
    assert all(
        got.carrier is fed.carrier for got, fed in zip(received, expected_sources, strict=True)
    )
    assert Counter(span.name for span in harness.finished_spans()) == {
        outer_span_name(PIPELINE_NAME): 2,
        call_span_name(splitter.role, splitter.name): len(envelopes),
        call_span_name(processor.role, processor.name): len(expected_sources),
        APPLICATION_NAME: 1,
    }
    parents = {
        envelope.message_index: ids(context)
        for envelope, context in zip((first, second), harness.outer_contexts, strict=True)
    }
    for role, sources in (
        (HandlerRole.SPLITTER, envelopes),
        (HandlerRole.PROCESSOR, expected_sources),
    ):
        spans = [
            span
            for span in harness.call_spans()
            if attribute(span, SpanAttribute.HANDLER_ROLE) == role
        ]
        assert [parent_ids(span) for span in spans] == [
            parents[source.message_index] for source in sources
        ]
        assert [attribute(span, SpanAttribute.MESSAGE_INDEX) for span in spans] == [
            source.message_index for source in sources
        ]
        assert [attribute(span, SpanAttribute.CALL_INDEX) for span in spans] == list(
            range(len(sources))
        )
        assert all(
            context_of_finished(span).trace_id != application.get_span_context().trace_id
            for span in spans
        )
        if role is HandlerRole.PROCESSOR:
            assert processor.span_contexts == [context_of_finished(span) for span in spans]


@pytest.mark.anyio
async def test_splitting_creates_no_outer_span_and_neither_ends_nor_reends_one(
    harness: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracer = tracer_for(harness.provider)
    open_outer = open_outer_span(tracer, PIPELINE_NAME, MESSAGE_INDEXES[0])
    ended_outer = open_outer_span(tracer, PIPELINE_NAME, MESSAGE_INDEXES[1])
    end_outer_span(ended_outer)
    open_end = Mock(wraps=open_outer.end)
    ended_end = Mock(wraps=ended_outer.end)
    monkeypatch.setattr(open_outer, open_outer.end.__name__, open_end)
    monkeypatch.setattr(ended_outer, ended_outer.end.__name__, ended_end)
    span_starts = Mock(wraps=harness._tracer.start_span)
    monkeypatch.setattr(harness._tracer, harness._tracer.start_span.__name__, span_starts)
    before = harness.outer_spans()
    splitter = WordSplitter(name=SPLITTER_NAME, description=SPLITTER_DESCRIPTION)
    run = harness.splitter_run_of(splitter)
    envelopes = [
        Envelope(StubMessage("red blue"), carrier_of(outer), message_index)
        for outer, message_index in zip((open_outer, ended_outer), MESSAGE_INDEXES[:2], strict=True)
    ]

    try:
        received = await run_stage_over(harness, run, envelopes)

        assert run.returned
        assert len(received) == len(envelopes) * len(PARTS)
        assert open_outer.is_recording()
        assert not ended_outer.is_recording()
        open_end.assert_not_called()
        ended_end.assert_not_called()
        assert harness.outer_spans() == before
        assert len(harness.finished_spans()) == len(before) + len(envelopes)
        assert span_starts.call_count == len(envelopes)
    finally:
        end_outer_span(open_outer)
