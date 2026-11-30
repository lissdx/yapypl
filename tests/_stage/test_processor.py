"""Tests of the processor stage, the Stage base it runs on, the run control and stage failures."""

import dataclasses
import threading
import time
from collections import Counter
from functools import partial

import anyio
import pytest
from anyio import lowlevel
from opentelemetry.trace import SpanKind, StatusCode

from yapypl._core import error_message, quoted
from yapypl._handler import HandlerMethod, HandlerRole
from yapypl._stage import Envelope, RunControl, StageFailure
from yapypl._tracing import (
    SpanAttribute,
    call_span_name,
    mark_splitter_parts,
    outer_span_name,
    root_context,
)

from ..stubs import (
    BlockingProcessor,
    RaisingProcessor,
    RecordingProcessor,
    StubMessage,
    UpperProcessor,
)
from .harness import (
    APPLICATION_NAME,
    DEADLINE_SECONDS,
    HANDLER_DESCRIPTION,
    HANDLER_NAME,
    MESSAGE_INDEXES,
    PIPELINE_NAME,
    STAGE_INDEX,
    TEXTS,
    Harness,
    application_span,
    attribute,
    context_of_finished,
    entered,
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

# The messages that the upper-case processor makes of the shared input texts.
RESULTS = tuple(StubMessage(text.upper()) for text in TEXTS)

# The exception text of a failing handler call, and the index of the call that raises.
ERROR_TEXT = "the handler failed"
SECOND_CALL = 1

# A failure of another stage of the pipeline: a step of its feeder.
FEEDER_STAGE_INDEX = 0
FEEDER_NAME = "questions"
FEEDER_ERROR_TEXT = "the feeder failed"

# The two texts that the run control owns: these tests are the tests of their owner, so the words
# of the two templates are written out. The error format, the quotes and the names come from
# their owners. The first is the description of the failure that processor_failure() gives.
FAILURE_TEXT = error_message(
    f"pipeline {quoted(PIPELINE_NAME)}: {HandlerRole.PROCESSOR} {quoted(HANDLER_NAME)}"
    f" (stage {STAGE_INDEX}) failed in {HandlerMethod.HANDLE}"
)
CANCELLED_TEXT = error_message(f"pipeline {quoted(PIPELINE_NAME)}: run cancelled")


def give_parts() -> tuple[StubMessage, ...]:
    """Return RESULTS as the parts of one call: an invoke whose result has a size."""
    return RESULTS


def processor_failure(cause: Exception) -> StageFailure:
    """Return the failure of a ``handle()`` call of the processor of the tests."""
    return StageFailure(
        pipeline_name=PIPELINE_NAME,
        stage_index=STAGE_INDEX,
        role=HandlerRole.PROCESSOR,
        handler_name=HANDLER_NAME,
        method=HandlerMethod.HANDLE,
        cause=cause,
    )


def feeder_failure() -> StageFailure:
    """Return a failure of another stage of the pipeline: a step of its feeder."""
    return StageFailure(
        pipeline_name=PIPELINE_NAME,
        stage_index=FEEDER_STAGE_INDEX,
        role=HandlerRole.FEEDER,
        handler_name=FEEDER_NAME,
        method=HandlerMethod.PRODUCE,
        cause=RuntimeError(FEEDER_ERROR_TEXT),
    )


@pytest.mark.anyio
async def test_each_result_is_sent_on_with_the_carrier_and_message_index_of_its_input(
    harness: Harness,
) -> None:
    run = harness.run_of(UpperProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION))
    envelopes = harness.envelopes(len(TEXTS))

    received = await run_stage_over(harness, run, envelopes)

    assert run.returned
    assert [envelope.message for envelope in received] == list(RESULTS)
    assert all(got.carrier is fed.carrier for got, fed in zip(received, envelopes, strict=True))
    assert [envelope.message_index for envelope in received] == list(MESSAGE_INDEXES)


@pytest.mark.anyio
async def test_the_stage_closes_its_producer_and_its_consumer_after_the_last_message(
    harness: Harness,
) -> None:
    run = harness.run_of(UpperProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION))
    closed_before_the_run = harness.stage_closed_its_ends()

    # The receiving loop of run_stage_over ends only when the stage closes its producer.
    received = await run_stage_over(harness, run, harness.envelopes(len(TEXTS)))

    assert not closed_before_the_run
    assert len(received) == len(TEXTS)
    assert run.returned
    assert harness.stage_closed_its_ends()


@pytest.mark.anyio
async def test_a_stage_whose_input_ends_without_a_message_makes_no_call_and_closes_its_ends(
    harness: Harness,
) -> None:
    processor = RecordingProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.run_of(processor)

    # With no envelope to feed, the feeding producer closes before anything is sent.
    received = await run_stage_over(harness, run, [])

    assert run.returned
    assert processor.thread_idents == []
    assert harness.call_spans() == []
    assert received == []
    assert harness.stage_closed_its_ends()


@pytest.mark.anyio
async def test_handle_runs_in_a_worker_thread_and_not_in_the_event_loop_thread(
    harness: Harness,
) -> None:
    processor = RecordingProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.run_of(processor)

    await run_stage_over(harness, run, harness.envelopes(1))

    (thread_ident,) = processor.thread_idents
    assert thread_ident != threading.get_ident()


@pytest.mark.anyio
async def test_each_call_span_is_a_child_of_the_outer_span_of_its_envelope_and_current_in_handle(
    harness: Harness,
) -> None:
    processor = RecordingProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.run_of(processor)

    # The application span is current where the stage runs and where the envelopes are fed.
    with application_span(harness.provider) as application:
        envelopes = harness.envelopes(len(TEXTS))
        await run_stage_over(harness, run, envelopes)
    spans = harness.call_spans()

    assert Counter(span.name for span in harness.finished_spans()) == {
        outer_span_name(PIPELINE_NAME): len(envelopes),
        call_span_name(processor.role, processor.name): len(envelopes),
        APPLICATION_NAME: 1,
    }
    assert [span.name for span in spans] == [call_span_name(processor.role, processor.name)] * len(
        envelopes
    )
    assert all(span.kind is SpanKind.INTERNAL for span in spans)
    assert [parent_ids(span) for span in spans] == [ids(outer) for outer in harness.outer_contexts]
    assert application.get_span_context().trace_id not in [
        context_of_finished(span).trace_id for span in spans
    ]
    assert [span.attributes for span in spans] == [
        {
            SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
            SpanAttribute.HANDLER_ROLE: HandlerRole.PROCESSOR,
            SpanAttribute.HANDLER_NAME: HANDLER_NAME,
            SpanAttribute.HANDLER_DESCRIPTION: HANDLER_DESCRIPTION,
            SpanAttribute.STAGE_INDEX: STAGE_INDEX,
            SpanAttribute.HANDLER_METHOD: HandlerMethod.HANDLE,
            SpanAttribute.CALL_INDEX: call_index,
            SpanAttribute.MESSAGE_INDEX: envelope.message_index,
        }
        for call_index, envelope in enumerate(envelopes)
    ]
    assert processor.span_contexts == [context_of_finished(span) for span in spans]


@pytest.mark.anyio
async def test_each_method_has_its_own_call_count_and_a_call_without_a_message_is_annotated(
    harness: Harness,
) -> None:
    processor = UpperProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    stage = harness.stage_of(processor)
    handle = partial(processor.handle, StubMessage(TEXTS[0]))
    (message_index, *_) = MESSAGE_INDEXES

    # The calls go straight to the base: one call of a second method, which has no message and
    # is annotated, between the calls of handle().
    with anyio.fail_after(DEADLINE_SECONDS):
        await stage._call(HandlerMethod.HANDLE, handle, root_context(), message_index)
        await stage._call(HandlerMethod.HANDLE, handle, root_context(), message_index)
        parts = await stage._call(
            HandlerMethod.FINISH, give_parts, root_context(), None, mark_splitter_parts
        )
        await stage._call(HandlerMethod.HANDLE, handle, root_context(), message_index)
    spans = harness.call_spans()
    first_handle, second_handle, finish, third_handle = spans

    assert parts is RESULTS
    assert [attribute(span, SpanAttribute.HANDLER_METHOD) for span in spans] == [
        HandlerMethod.HANDLE,
        HandlerMethod.HANDLE,
        HandlerMethod.FINISH,
        HandlerMethod.HANDLE,
    ]
    assert [attribute(span, SpanAttribute.CALL_INDEX) for span in spans] == [0, 1, 0, 2]
    assert attribute(finish, SpanAttribute.SPLITTER_PARTS) == len(RESULTS)
    assert finish.attributes is not None
    assert SpanAttribute.MESSAGE_INDEX not in finish.attributes
    assert all(
        attribute(span, SpanAttribute.MESSAGE_INDEX) == message_index
        for span in (first_handle, second_handle, third_handle)
    )


@pytest.mark.anyio
async def test_a_call_span_covers_only_the_handler_call(harness: Harness) -> None:
    run = harness.run_of(UpperProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION))
    (envelope,) = harness.envelopes(1)

    # A failed assertion inside the task group cancels the stage, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await anyio.wait_all_tasks_blocked()
            assert harness.stage_waits_to_receive()
            while_the_stage_waits_to_receive = time.time_ns()

            await harness.feeding.send(envelope)
            await until(harness.stage_waits_to_send)
            while_the_stage_waits_to_send = time.time_ns()
            await anext(aiter(harness.receiving))
            harness.feeding.close()

            (span,) = harness.call_spans()
            assert span.start_time is not None
            assert span.end_time is not None
            assert while_the_stage_waits_to_receive <= span.start_time
            assert span.start_time <= span.end_time
            assert span.end_time <= while_the_stage_waits_to_send

    assert run.returned


@pytest.mark.anyio
async def test_the_stage_makes_one_handler_call_at_a_time(harness: Harness) -> None:
    processor = BlockingProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.run_of(processor)
    first, second = harness.envelopes(2)
    received: list[Envelope] = []

    # A failed assertion inside the task group cancels the waiting tasks, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await harness.feeding.send(first)
            assert await entered(processor)
            processor.entered.clear()

            tasks.start_soon(feed_then_close, harness.feeding, [second])
            await anyio.wait_all_tasks_blocked()
            assert harness.a_send_to_the_stage_waits()
            assert not processor.entered.is_set()

            processor.release.set()
            async for envelope in harness.receiving:
                received.append(envelope)

    assert processor.entered.is_set()
    assert [envelope.message for envelope in received] == list(RESULTS[:2])
    assert run.returned


@pytest.mark.anyio
async def test_a_raising_handler_leaves_an_error_span_records_the_failure_and_cancels_the_scope(
    harness: Harness,
) -> None:
    error = ValueError(ERROR_TEXT)
    processor = RaisingProcessor(
        SECOND_CALL, error, name=HANDLER_NAME, description=HANDLER_DESCRIPTION
    )
    run = harness.run_of(processor)

    received = await run_stage_over(harness, run, harness.envelopes(2))
    first_span, second_span = harness.call_spans()
    failure = harness.control.failure

    assert run.returned
    assert not run.cancelled
    assert [envelope.message for envelope in received] == list(RESULTS[:1])
    assert first_span.status.status_code is StatusCode.UNSET
    assert second_span.status.status_code is StatusCode.ERROR
    assert records_exception(second_span, error)
    assert failure == processor_failure(error)
    assert failure is not None
    assert failure.role == processor.role
    assert failure.handler_name == processor.name
    assert failure.cause is error
    assert run.scope.cancel_called
    assert harness.stage_closed_its_ends()


@pytest.mark.anyio
async def test_a_second_failure_is_recorded_on_its_own_span_and_not_in_the_run_control(
    harness: Harness,
) -> None:
    error = ValueError(ERROR_TEXT)
    processor = BlockingProcessor(error, name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.run_of(processor)
    (envelope,) = harness.envelopes(1)
    first_failure = feeder_failure()
    received: list[Envelope] = []

    # A failed assertion inside the task group cancels the waiting tasks, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await harness.feeding.send(envelope)
            assert await entered(processor)

            # Another stage fails first, while the call of this stage still runs.
            harness.control.fail(first_failure)
            processor.release.set()
            async for sent_on in harness.receiving:
                received.append(sent_on)

    (span,) = harness.call_spans()
    assert run.returned
    assert span.status.status_code is StatusCode.ERROR
    assert records_exception(span, error)
    assert harness.control.failure is first_failure
    assert received == []


@pytest.mark.anyio
async def test_no_handler_call_starts_after_the_scope_is_cancelled(harness: Harness) -> None:
    processor = RecordingProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.run_of(processor)
    (envelope,) = harness.envelopes(1)
    received: list[Envelope] = []

    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await anyio.wait_all_tasks_blocked()
            assert harness.stage_waits_to_receive()

            # The send hands the envelope to the waiting stage and returns without yielding
            # again, so the scope is cancelled before the stage runs with the envelope.
            await harness.feeding.send(envelope)
            run.scope.cancel()
            assert not harness.stage_waits_to_receive()
            async for sent_on in harness.receiving:
                received.append(sent_on)

    assert run.cancelled
    assert not run.returned
    assert processor.thread_idents == []
    assert harness.call_spans() == []
    assert received == []
    assert harness.control.failure is None
    assert harness.stage_closed_its_ends()


@pytest.mark.anyio
async def test_a_run_cancelled_while_a_call_runs_waits_for_the_call_and_sends_nothing_on(
    harness: Harness,
) -> None:
    processor = BlockingProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION)
    run = harness.run_of(processor)
    (envelope,) = harness.envelopes(1)
    received: list[Envelope] = []

    # A failed assertion inside the task group cancels the waiting tasks, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            await harness.feeding.send(envelope)
            assert await entered(processor)

            run.scope.cancel()
            await anyio.wait_all_tasks_blocked()
            assert not run.cancelled
            assert not run.returned
            assert harness.call_spans() == []

            processor.release.set()
            async for sent_on in harness.receiving:
                received.append(sent_on)

    (span,) = harness.call_spans()
    assert run.cancelled
    assert not run.returned
    assert span.status.status_code is StatusCode.UNSET
    assert span.events == ()
    assert received == []
    assert harness.control.failure is None
    assert harness.stage_closed_its_ends()


@pytest.mark.anyio
async def test_a_stream_error_propagates_from_the_run_and_the_stage_still_closes_its_ends(
    harness: Harness,
) -> None:
    stage = harness.stage_of(UpperProcessor(name=HANDLER_NAME, description=HANDLER_DESCRIPTION))
    (envelope,) = harness.envelopes(1)

    # The next stage is gone: the send of the stage fails at once with the AnyIO error.
    harness.receiving.close()
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(harness.feeding.send, envelope)
            with pytest.raises(anyio.BrokenResourceError):
                await stage.run()

    assert harness.control.failure is None
    assert harness.stage_closed_its_ends()


@pytest.mark.anyio
@pytest.mark.parametrize(("consumer", "producer"), [(False, True), (True, False)])
async def test_a_stage_with_one_stream_end_closes_the_end_it_got(
    harness: Harness, consumer: bool, producer: bool
) -> None:
    stage = harness.idle_stage(consumer=consumer, producer=producer)
    closed_before_the_run = (
        harness.stage_closed_its_consumer() or harness.stage_closed_its_producer()
    )

    await stage.run()

    assert not closed_before_the_run
    assert harness.stage_closed_its_consumer() is consumer
    assert harness.stage_closed_its_producer() is producer


def test_a_failure_description_names_the_pipeline_the_stage_the_handler_and_the_method() -> None:
    failure = processor_failure(ValueError(ERROR_TEXT))

    assert failure.description == FAILURE_TEXT


def test_a_failure_description_does_not_repeat_the_message_of_its_cause() -> None:
    failure = processor_failure(ValueError(ERROR_TEXT))

    assert ERROR_TEXT not in failure.description


@pytest.mark.parametrize("name", [field.name for field in dataclasses.fields(StageFailure)])
def test_a_stage_failure_is_frozen(name: str) -> None:
    error = ValueError(ERROR_TEXT)
    failure = processor_failure(error)

    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(failure, name, FEEDER_NAME)

    assert failure == processor_failure(error)


def test_the_stop_description_before_a_failure_is_the_cancelled_text() -> None:
    control = RunControl(PIPELINE_NAME)

    assert control.failure is None
    assert control.stop_description() == CANCELLED_TEXT


def test_after_two_failures_the_run_control_keeps_and_describes_the_first() -> None:
    control = RunControl(PIPELINE_NAME)
    first = processor_failure(ValueError(ERROR_TEXT))
    second = feeder_failure()

    control.fail(first)
    control.fail(second)

    assert control.failure is first
    assert control.stop_description() == FAILURE_TEXT
    assert second.description != FAILURE_TEXT


@pytest.mark.anyio
async def test_the_first_failure_cancels_the_bound_scope() -> None:
    control = RunControl(PIPELINE_NAME)
    failure = feeder_failure()

    with anyio.CancelScope() as scope:
        control.bind(scope)
        assert not scope.cancel_called
        control.fail(failure)

    assert scope.cancel_called
    assert control.failure is failure


@pytest.mark.anyio
async def test_a_failure_without_a_bound_scope_is_kept_and_cancels_nothing() -> None:
    control = RunControl(PIPELINE_NAME)
    failure = feeder_failure()

    # A cancellation of the scope that the call runs in would end the checkpoint.
    with anyio.CancelScope() as scope:
        control.fail(failure)
        await lowlevel.checkpoint()

    assert control.failure is failure
    assert not scope.cancel_called
