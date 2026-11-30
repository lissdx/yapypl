"""Tests of feeder iteration, its per-step traces, failures and cancellation."""

import threading
import time
from collections import Counter
from typing import TYPE_CHECKING

import anyio
import pytest
from opentelemetry import trace
from opentelemetry.trace import SpanKind, StatusCode

from yapypl._handler import HandlerMethod, HandlerRole
from yapypl._stage import Envelope, Producer, RunControl, StageFailure
from yapypl._tracing import SpanAttribute, call_span_name, outer_span_name, parent_context

from ..stubs import (
    BlockingFeeder,
    ListFeeder,
    RaisingFeeder,
    RaisingProduceFeeder,
    RecordingFeeder,
    StubMessage,
)
from .harness import (
    APPLICATION_NAME,
    DEADLINE_SECONDS,
    PIPELINE_NAME,
    TEXTS,
    Harness,
    application_span,
    attribute,
    context_of_finished,
    entered,
    ids,
    parent_ids,
    records_exception,
    run_stage_over,
    until,
)
from .harness import HANDLER_NAME as PROCESSOR_NAME
from .harness import STAGE_INDEX as PROCESSOR_INDEX
from .harness import harness as harness

if TYPE_CHECKING:
    from opentelemetry.sdk.trace import ReadableSpan

    from yapypl._handler import FeederHandler

HANDLER_NAME = "questions"
HANDLER_DESCRIPTION = "gives each input text in order"
STAGE_INDEX = 0
MESSAGES = tuple(StubMessage(text) for text in TEXTS)
ERROR_TEXT = "the feeder failed"

# A replacement for the description owner, to catch duplicated cancellation text in a consumer.
STOP_DESCRIPTION = "a stop description supplied by the run control"


@pytest.mark.anyio
@pytest.mark.parametrize("messages", [(), MESSAGES])
async def test_messages_are_sent_in_order_and_exhaustion_closes_the_producer(
    harness: Harness, messages: tuple[StubMessage, ...]
) -> None:
    feeder = ListFeeder(messages, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.feeder_run_of(feeder)
    assert not harness.stage_closed_its_producer()

    received = await run_stage_over(harness, run, [])

    assert [envelope.message for envelope in received] == list(messages)
    assert all(
        envelope.message is message for envelope, message in zip(received, messages, strict=True)
    )
    assert [envelope.message_index for envelope in received] == list(range(len(messages)))
    assert run.returned
    assert not run.cancelled
    assert harness.control.failure is None
    assert harness.stage_closed_its_producer()
    outers, calls = harness.outer_spans(), harness.call_spans()
    assert len(outers) == len(calls) == len(messages) + 1
    assert len(harness.finished_spans()) == 2 * (len(messages) + 1)
    for spans in (outers, calls):
        assert [attribute(span, SpanAttribute.FEEDER_EXHAUSTED) for span in spans] == [
            *([None] * len(messages)),
            True,
        ]
        assert all(span.status.status_code is StatusCode.UNSET for span in spans)
        assert all(span.events == () for span in spans)


@pytest.mark.anyio
async def test_each_step_has_its_own_root_and_child_call_with_the_context_in_its_envelope(
    harness: Harness,
) -> None:
    feeder = RecordingFeeder(MESSAGES, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.feeder_run_of(feeder)

    with application_span(harness.provider) as application:
        received = await run_stage_over(harness, run, [])
    outers, calls = harness.outer_spans(), harness.call_spans()
    step_count = len(MESSAGES) + 1

    assert Counter(span.name for span in harness.finished_spans()) == {
        outer_span_name(PIPELINE_NAME): step_count,
        call_span_name(feeder.role, feeder.name): step_count,
        APPLICATION_NAME: 1,
    }
    assert all(span.kind is SpanKind.INTERNAL for span in [*outers, *calls])
    assert all(span.parent is None for span in outers)
    trace_ids = {context_of_finished(span).trace_id for span in outers}
    assert len(trace_ids) == step_count
    assert application.get_span_context().trace_id not in trace_ids
    assert [parent_ids(span) for span in calls] == [
        ids(context_of_finished(span)) for span in outers
    ]
    assert [span.attributes for span in outers] == [
        {
            SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
            SpanAttribute.MESSAGE_INDEX: index,
            **({SpanAttribute.FEEDER_EXHAUSTED: True} if index == len(MESSAGES) else {}),
        }
        for index in range(step_count)
    ]
    assert [span.attributes for span in calls] == [
        {
            SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
            SpanAttribute.HANDLER_ROLE: HandlerRole.FEEDER,
            SpanAttribute.HANDLER_NAME: HANDLER_NAME,
            SpanAttribute.HANDLER_DESCRIPTION: HANDLER_DESCRIPTION,
            SpanAttribute.STAGE_INDEX: STAGE_INDEX,
            SpanAttribute.HANDLER_METHOD: HandlerMethod.PRODUCE,
            SpanAttribute.CALL_INDEX: index,
            SpanAttribute.MESSAGE_INDEX: index,
            **({SpanAttribute.FEEDER_EXHAUSTED: True} if index == len(MESSAGES) else {}),
        }
        for index in range(step_count)
    ]
    assert [
        ids(trace.get_current_span(parent_context(envelope.carrier)).get_span_context())
        for envelope in received
    ] == [ids(context_of_finished(span)) for span in outers[:-1]]
    for outer, call in zip(outers, calls, strict=True):
        assert outer.start_time is not None and outer.end_time is not None
        assert call.start_time is not None and call.end_time is not None
        assert outer.start_time <= call.start_time <= call.end_time <= outer.end_time
    # All library spans are the alternating call/outer pair for each step, never a run span.
    assert list(harness.finished_spans()[:-1]) == [
        span for pair in zip(calls, outers, strict=True) for span in pair
    ]


@pytest.mark.anyio
async def test_produce_runs_once_in_the_first_worker_call_and_iteration_in_each_worker_call(
    harness: Harness,
) -> None:
    feeder = RecordingFeeder(MESSAGES, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.feeder_run_of(feeder)

    await run_stage_over(harness, run, [])
    calls = harness.call_spans()

    assert len(feeder.produce_thread_idents) == 1
    assert len(feeder.step_thread_idents) == len(MESSAGES) + 1
    assert all(
        ident != threading.get_ident()
        for ident in [*feeder.produce_thread_idents, *feeder.step_thread_idents]
    )
    assert feeder.produce_span_contexts == [context_of_finished(calls[0])]
    assert feeder.step_span_contexts == [context_of_finished(span) for span in calls]


@pytest.mark.anyio
async def test_outer_and_call_end_before_send_and_backpressure_prevents_the_next_step(
    harness: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    feeder = RecordingFeeder(MESSAGES, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.feeder_run_of(feeder)
    original_send = Producer.send
    at_send: list[tuple[int, tuple[ReadableSpan, ...]]] = []

    async def observe_send(producer: Producer, envelope: Envelope) -> None:
        at_send.append((time.time_ns(), harness.finished_spans()))
        await original_send(producer, envelope)

    monkeypatch.setattr(Producer, Producer.send.__name__, observe_send)
    received: list[Envelope] = []
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await until(harness.stage_waits_to_send)
            await anyio.wait_all_tasks_blocked()
            assert len(feeder.step_thread_idents) == 1
            assert len(harness.finished_spans()) == 2
            assert not run.returned
            async for envelope in harness.receiving:
                received.append(envelope)

    assert run.returned
    assert len(received) == len(at_send) == len(MESSAGES)
    for index, (send_time, finished) in enumerate(at_send):
        assert len(finished) == 2 * (index + 1)
        call, outer = finished[-2:]
        assert call.end_time is not None and outer.end_time is not None
        assert call.end_time <= outer.end_time <= send_time
        assert outer.status.status_code is StatusCode.UNSET
        assert attribute(outer, SpanAttribute.MESSAGE_INDEX) == index


@pytest.mark.anyio
@pytest.mark.parametrize("raising_index", [None, 0, 1, len(MESSAGES)])
async def test_produce_or_step_failure_records_the_call_and_fails_the_outer_then_closes(
    harness: Harness, raising_index: int | None
) -> None:
    error = ValueError(ERROR_TEXT)
    feeder: FeederHandler[StubMessage]
    if raising_index is None:
        feeder = RaisingProduceFeeder(error, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    else:
        feeder = RaisingFeeder(
            MESSAGES, raising_index, error, name=HANDLER_NAME, description=HANDLER_DESCRIPTION
        )
    run = harness.feeder_run_of(feeder)

    received = await run_stage_over(harness, run, [])
    failed_index = raising_index if raising_index is not None else 0
    outers, calls = harness.outer_spans(), harness.call_spans()
    failure = harness.control.failure

    assert [envelope.message for envelope in received] == list(MESSAGES[:failed_index])
    assert run.returned
    assert not run.cancelled
    assert run.scope.cancel_called
    assert harness.stage_closed_its_producer()
    assert failure == StageFailure(
        pipeline_name=PIPELINE_NAME,
        stage_index=STAGE_INDEX,
        role=feeder.role,
        handler_name=feeder.name,
        method=HandlerMethod.PRODUCE,
        cause=error,
    )
    assert failure is not None and failure.cause is error
    assert len(outers) == len(calls) == failed_index + 1
    assert len(harness.finished_spans()) == 2 * (failed_index + 1)
    assert calls[-1].status.status_code is StatusCode.ERROR
    assert records_exception(calls[-1], error)
    assert outers[-1].status.status_code is StatusCode.ERROR
    assert (
        outers[-1].status.description == harness.control.stop_description() == failure.description
    )
    assert parent_ids(calls[-1]) == ids(context_of_finished(outers[-1]))
    assert all(span.status.status_code is StatusCode.UNSET for span in [*outers[:-1], *calls[:-1]])
    assert all(
        attribute(span, SpanAttribute.FEEDER_EXHAUSTED) is None for span in [*outers, *calls]
    )


@pytest.mark.anyio
@pytest.mark.parametrize("messages", [(), MESSAGES])
@pytest.mark.parametrize("another_stage_failed", [False, True])
async def test_cancellation_waits_for_the_blocking_step_discards_it_and_propagates(
    harness: Harness, messages: tuple[StubMessage, ...], another_stage_failed: bool
) -> None:
    feeder = BlockingFeeder(messages, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.feeder_run_of(feeder)
    received: list[Envelope] = []
    first_failure = (
        StageFailure(
            pipeline_name=PIPELINE_NAME,
            stage_index=PROCESSOR_INDEX,
            role=HandlerRole.PROCESSOR,
            handler_name=PROCESSOR_NAME,
            method=HandlerMethod.HANDLE,
            cause=ValueError(ERROR_TEXT),
        )
        if another_stage_failed
        else None
    )

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                assert await entered(feeder)
                if first_failure is None:
                    run.scope.cancel()
                else:
                    harness.control.fail(first_failure)
                await anyio.wait_all_tasks_blocked()
                assert not run.cancelled
                assert not run.returned
                assert harness.finished_spans() == ()
                assert not harness.stage_closed_its_producer()
            finally:
                feeder.release.set()
            async for envelope in harness.receiving:
                received.append(envelope)

    (outer,), (call,) = harness.outer_spans(), harness.call_spans()
    assert run.cancelled
    assert not run.returned
    assert received == []
    assert harness.control.failure is first_failure
    assert run.scope.cancel_called
    assert harness.stage_closed_its_producer()
    assert len(harness.finished_spans()) == 2
    assert call.status.status_code is StatusCode.UNSET
    assert call.events == ()
    assert attribute(call, SpanAttribute.FEEDER_EXHAUSTED) is (None if messages else True)
    assert outer.status.status_code is StatusCode.ERROR
    assert outer.status.description == harness.control.stop_description()
    if first_failure is not None:
        assert outer.status.description == first_failure.description
    assert attribute(outer, SpanAttribute.FEEDER_EXHAUSTED) is None
    assert parent_ids(call) == ids(context_of_finished(outer))


@pytest.mark.anyio
async def test_cancellation_before_the_first_call_runs_no_handler_and_uses_the_description_owner(
    harness: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    feeder = RecordingFeeder(MESSAGES, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.feeder_run_of(feeder)

    def stop_description(_control: RunControl) -> str:
        return STOP_DESCRIPTION

    monkeypatch.setattr(RunControl, RunControl.stop_description.__name__, stop_description)
    run.scope.cancel()

    received = await run_stage_over(harness, run, [])

    assert run.cancelled
    assert not run.returned
    assert received == []
    assert feeder.produce_thread_idents == feeder.step_thread_idents == []
    assert harness.call_spans() == []
    (outer,) = harness.outer_spans()
    assert outer.status.status_code is StatusCode.ERROR
    assert outer.status.description == STOP_DESCRIPTION
    assert harness.stage_closed_its_producer()


@pytest.mark.anyio
async def test_cancellation_during_send_keeps_the_finished_outer_and_starts_no_new_call(
    harness: Harness,
) -> None:
    feeder = RecordingFeeder(MESSAGES, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.feeder_run_of(feeder)
    received: list[Envelope] = []
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await until(harness.stage_waits_to_send)
            run.scope.cancel()
            await until(harness.stage_closed_its_producer)
            async for envelope in harness.receiving:
                received.append(envelope)

    assert run.cancelled
    assert not run.returned
    assert received == []
    assert len(feeder.step_thread_idents) == 1
    assert len(harness.finished_spans()) == 2
    assert all(span.status.status_code is StatusCode.UNSET for span in harness.finished_spans())
    assert harness.control.failure is None
