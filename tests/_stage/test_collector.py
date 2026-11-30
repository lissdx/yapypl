"""Tests of ordered collection, the retained result, finish tracing and cancellation."""

import threading
import time
from collections import Counter

import anyio
import pytest
from opentelemetry.trace import SpanKind, StatusCode

from yapypl._handler import HandlerMethod, HandlerRole
from yapypl._stage import StageFailure
from yapypl._tracing import SpanAttribute, call_span_name, outer_span_name

from ..stubs import (
    BlockingCollector,
    ListCollector,
    RaisingCollector,
    RecordingCollector,
    StubMessage,
)
from .harness import (
    APPLICATION_NAME,
    DEADLINE_SECONDS,
    PIPELINE_NAME,
    STAGE_INDEX,
    TEXTS,
    Harness,
    StageRun,
    application_span,
    attribute,
    context_of_finished,
    entered,
    feed_then_close,
    ids,
    parent_ids,
    records_exception,
    until,
)
from .harness import HANDLER_NAME as PROCESSOR_NAME
from .harness import harness as harness

HANDLER_NAME = "collect"
HANDLER_DESCRIPTION = "keeps each message and returns the final result"
ERROR_TEXT = "the collector failed"
SECOND_CALL = 1


@pytest.mark.anyio
@pytest.mark.parametrize("count", [0, len(TEXTS)])
async def test_the_collector_keeps_every_message_in_order_and_closes_its_consumer(
    harness: Harness, count: int
) -> None:
    collector = ListCollector(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)
    envelopes = harness.envelopes(count)
    assert not harness.stage_closed_its_consumer()

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await feed_then_close(harness.feeding, envelopes)

    assert run.returned
    assert not run.cancelled
    assert harness.control.failure is None
    assert stage.result == [envelope.message for envelope in envelopes]
    assert all(
        message is envelope.message
        for message, envelope in zip(stage.result, envelopes, strict=True)
    )
    assert harness.stage_closed_its_consumer()
    assert not harness.stage_closed_its_producer()


@pytest.mark.anyio
async def test_finish_waits_for_input_to_close_then_runs_once_and_retains_its_exact_result(
    harness: Harness,
) -> None:
    result = object()
    collector = RecordingCollector(result, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)
    envelopes = harness.envelopes(len(TEXTS))
    send_times: list[int] = []
    receive_waits: list[int] = []
    eof_closed_at: int | None = None

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await until(harness.stage_waits_to_receive)
            receive_waits.append(time.time_ns())
            for envelope in envelopes:
                await anyio.wait_all_tasks_blocked()
                send_times.append(time.time_ns())
                await harness.feeding.send(envelope)
                await until(harness.stage_waits_to_receive)
                receive_waits.append(time.time_ns())

            assert collector.messages == [envelope.message for envelope in envelopes]
            assert collector.methods == [HandlerMethod.HANDLE] * len(envelopes)
            assert len(harness.call_spans()) == len(envelopes)
            assert not run.returned
            harness.feeding.close()
            eof_closed_at = time.time_ns()

    *handles, finish = harness.call_spans()
    for index, handle in enumerate(handles):
        assert handle.start_time is not None and handle.end_time is not None
        assert receive_waits[index] <= send_times[index] <= handle.start_time
        assert handle.start_time <= handle.end_time <= receive_waits[index + 1]
    assert finish.start_time is not None
    assert eof_closed_at is not None
    assert receive_waits[-1] <= eof_closed_at <= finish.start_time
    assert run.returned
    assert collector.methods == [*([HandlerMethod.HANDLE] * len(envelopes)), HandlerMethod.FINISH]
    assert stage.result is result
    assert harness.stage_closed_its_consumer()


@pytest.mark.anyio
async def test_a_second_send_waits_for_the_first_handle_and_both_complete_before_finish(
    harness: Harness,
) -> None:
    collector = BlockingCollector(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)
    first, second = harness.envelopes(2)

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                await harness.feeding.send(first)
                assert await entered(collector)
                collector.entered.clear()
                tasks.start_soon(feed_then_close, harness.feeding, [second])
                await until(harness.a_send_to_the_stage_waits)
                await anyio.wait_all_tasks_blocked()
                assert harness.a_send_to_the_stage_waits()
                assert not collector.entered.is_set()
                assert collector.methods == []
                assert harness.call_spans() == []
                assert not run.returned
            finally:
                collector.release.set()

    first_handle, second_handle, finish = harness.call_spans()
    assert collector.entered.is_set()
    assert collector.messages == [first.message, second.message]
    assert collector.methods == [HandlerMethod.HANDLE, HandlerMethod.HANDLE, HandlerMethod.FINISH]
    assert first_handle.end_time is not None and second_handle.start_time is not None
    assert second_handle.end_time is not None and finish.start_time is not None
    assert first_handle.end_time <= second_handle.start_time
    assert second_handle.end_time <= finish.start_time
    assert run.returned
    assert harness.control.failure is None
    assert harness.stage_closed_its_consumer()


@pytest.mark.anyio
async def test_parts_with_a_repeated_carrier_are_collected_as_sibling_calls(
    harness: Harness,
) -> None:
    collector = ListCollector(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)
    first, second = harness.envelopes(2)
    envelopes = [first, second, first.with_message(StubMessage(TEXTS[2]))]

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await feed_then_close(harness.feeding, envelopes)

    *handles, _finish = harness.call_spans()
    first_parent, second_parent = harness.outer_contexts
    assert run.returned
    assert stage.result == [envelope.message for envelope in envelopes]
    assert [attribute(span, SpanAttribute.CALL_INDEX) for span in handles] == list(
        range(len(envelopes))
    )
    assert [attribute(span, SpanAttribute.MESSAGE_INDEX) for span in handles] == [
        first.message_index,
        second.message_index,
        first.message_index,
    ]
    assert [parent_ids(span) for span in handles] == [
        ids(first_parent),
        ids(second_parent),
        ids(first_parent),
    ]
    assert len({ids(context_of_finished(span)) for span in handles}) == len(envelopes)


@pytest.mark.anyio
@pytest.mark.parametrize("count", [0, len(TEXTS)])
@pytest.mark.parametrize("result", [None, object()])
async def test_both_methods_run_in_worker_call_spans_and_finish_has_its_own_trace_root(
    harness: Harness, count: int, result: object
) -> None:
    collector = RecordingCollector(result, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)

    with application_span(harness.provider) as application:
        envelopes = harness.envelopes(count)
        with anyio.fail_after(DEADLINE_SECONDS):
            async with anyio.create_task_group() as tasks:
                tasks.start_soon(run.run)
                await feed_then_close(harness.feeding, envelopes)
    *handles, finish = harness.call_spans()

    assert run.returned
    assert stage.result is result
    assert collector.methods == [*([HandlerMethod.HANDLE] * count), HandlerMethod.FINISH]
    assert all(ident != threading.get_ident() for ident in collector.thread_idents)
    assert len(collector.thread_idents) == count + 1
    assert collector.span_contexts == [context_of_finished(span) for span in [*handles, finish]]
    assert Counter(span.name for span in harness.finished_spans()) == {
        **({outer_span_name(PIPELINE_NAME): count} if count else {}),
        call_span_name(collector.role, collector.name): count + 1,
        APPLICATION_NAME: 1,
    }
    assert [parent_ids(span) for span in handles] == [
        ids(context) for context in harness.outer_contexts
    ]
    assert finish.parent is None
    assert context_of_finished(finish).trace_id not in {
        application.get_span_context().trace_id,
        *(context.trace_id for context in harness.outer_contexts),
    }
    assert all(
        context_of_finished(span).trace_id != application.get_span_context().trace_id
        for span in handles
    )
    common = {
        SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
        SpanAttribute.HANDLER_ROLE: HandlerRole.COLLECTOR,
        SpanAttribute.HANDLER_NAME: HANDLER_NAME,
        SpanAttribute.HANDLER_DESCRIPTION: HANDLER_DESCRIPTION,
        SpanAttribute.STAGE_INDEX: STAGE_INDEX,
    }
    assert [span.attributes for span in handles] == [
        {
            **common,
            SpanAttribute.HANDLER_METHOD: HandlerMethod.HANDLE,
            SpanAttribute.CALL_INDEX: call_index,
            SpanAttribute.MESSAGE_INDEX: envelope.message_index,
        }
        for call_index, envelope in enumerate(envelopes)
    ]
    assert finish.attributes == {
        **common,
        SpanAttribute.HANDLER_METHOD: HandlerMethod.FINISH,
        SpanAttribute.CALL_INDEX: 0,
    }
    assert all(span.kind is SpanKind.INTERNAL for span in [*handles, finish])
    assert all(span.status.status_code is StatusCode.UNSET for span in [*handles, finish])
    assert all(span.events == () for span in [*handles, finish])


@pytest.mark.anyio
async def test_cancellation_before_the_run_skips_all_calls_and_closes_the_consumer(
    harness: Harness,
) -> None:
    collector = RecordingCollector(None, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)
    harness.feeding.close()
    run.scope.cancel()

    with anyio.fail_after(DEADLINE_SECONDS):
        await run.run()

    assert run.cancelled
    assert not run.returned
    assert collector.methods == []
    assert harness.call_spans() == []
    assert harness.control.failure is None
    assert harness.stage_closed_its_consumer()


@pytest.mark.anyio
@pytest.mark.parametrize("count", [0, len(TEXTS)])
async def test_cancellation_while_waiting_for_eof_prevents_finish(
    harness: Harness, count: int
) -> None:
    collector = RecordingCollector(None, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)
    envelopes = harness.envelopes(count)

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            for envelope in envelopes:
                await harness.feeding.send(envelope)
            await until(harness.stage_waits_to_receive)
            run.scope.cancel()
            harness.feeding.close()

    assert run.cancelled
    assert not run.returned
    assert collector.methods == [HandlerMethod.HANDLE] * count
    assert len(harness.call_spans()) == count
    assert harness.control.failure is None
    assert harness.stage_closed_its_consumer()


@pytest.mark.anyio
@pytest.mark.parametrize("another_stage_failed", [False, True])
async def test_cancellation_during_the_last_handle_waits_for_it_and_never_starts_finish(
    harness: Harness, another_stage_failed: bool
) -> None:
    collector = BlockingCollector(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)
    (envelope,) = harness.envelopes(1)
    first_failure = (
        StageFailure(
            pipeline_name=PIPELINE_NAME,
            stage_index=STAGE_INDEX - 1,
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
                await harness.feeding.send(envelope)
                harness.feeding.close()
                assert await entered(collector)
                if first_failure is None:
                    run.scope.cancel()
                else:
                    harness.control.fail(first_failure)
                await anyio.wait_all_tasks_blocked()
                assert not run.cancelled
                assert not run.returned
                assert not harness.stage_closed_its_consumer()
                assert harness.call_spans() == []
            finally:
                collector.release.set()

    (handle,) = harness.call_spans()
    assert run.cancelled
    assert not run.returned
    assert collector.messages == [envelope.message]
    assert collector.methods == [HandlerMethod.HANDLE]
    assert attribute(handle, SpanAttribute.HANDLER_METHOD) == HandlerMethod.HANDLE
    assert handle.status.status_code is StatusCode.UNSET
    assert handle.events == ()
    assert harness.control.failure is first_failure
    assert run.scope.cancel_called
    assert harness.stage_closed_its_consumer()


@pytest.mark.anyio
@pytest.mark.parametrize("method", [HandlerMethod.HANDLE, HandlerMethod.FINISH])
async def test_a_failing_call_records_its_original_cause_and_closes_without_later_calls(
    harness: Harness, method: HandlerMethod
) -> None:
    error = ValueError(ERROR_TEXT)
    raising_index = SECOND_CALL if method is HandlerMethod.HANDLE else 0
    collector = RaisingCollector(
        raising_index, error, method, name=HANDLER_NAME, description=HANDLER_DESCRIPTION
    )
    stage = harness.collector_stage_of(collector)
    run = StageRun(stage, harness.control)
    envelopes = harness.envelopes(len(TEXTS))
    input_count = SECOND_CALL + 1 if method is HandlerMethod.HANDLE else len(envelopes)

    with application_span(harness.provider) as application, anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            for envelope in envelopes[:input_count]:
                await harness.feeding.send(envelope)
            if method is HandlerMethod.FINISH:
                harness.feeding.close()
            await until(harness.stage_closed_its_consumer)
            if method is HandlerMethod.HANDLE:
                with pytest.raises(anyio.BrokenResourceError):
                    await harness.feeding.send(envelopes[input_count])
                harness.feeding.close()

    *successful, failed = harness.call_spans()
    failure = harness.control.failure
    expected_methods = [HandlerMethod.HANDLE] * input_count
    if method is HandlerMethod.FINISH:
        expected_methods.append(HandlerMethod.FINISH)
    assert [attribute(span, SpanAttribute.HANDLER_METHOD) for span in [*successful, failed]] == (
        expected_methods
    )
    assert run.returned
    assert not run.cancelled
    assert run.scope.cancel_called
    assert harness.stage_closed_its_consumer()
    assert failure == StageFailure(
        pipeline_name=PIPELINE_NAME,
        stage_index=STAGE_INDEX,
        role=collector.role,
        handler_name=collector.name,
        method=method,
        cause=error,
    )
    assert failure is not None and failure.cause is error
    assert attribute(failed, SpanAttribute.CALL_INDEX) == raising_index
    assert failed.status.status_code is StatusCode.ERROR
    assert records_exception(failed, error)
    assert all(span.status.status_code is StatusCode.UNSET for span in successful)
    if method is HandlerMethod.FINISH:
        assert failed.parent is None
        assert context_of_finished(failed).trace_id not in {
            application.get_span_context().trace_id,
            *(context.trace_id for context in harness.outer_contexts),
        }
        assert failed.name == call_span_name(collector.role, collector.name)
        assert failed.kind is SpanKind.INTERNAL
        assert failed.attributes == {
            SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
            SpanAttribute.HANDLER_ROLE: collector.role,
            SpanAttribute.HANDLER_NAME: collector.name,
            SpanAttribute.HANDLER_DESCRIPTION: collector.description,
            SpanAttribute.STAGE_INDEX: STAGE_INDEX,
            SpanAttribute.HANDLER_METHOD: HandlerMethod.FINISH,
            SpanAttribute.CALL_INDEX: 0,
        }
