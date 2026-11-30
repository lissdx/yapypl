"""Tests of the spans: names, attribute keys, the tracer, outer spans, the carrier, call spans."""

import dataclasses
import time
import traceback
from contextlib import contextmanager
from functools import partial
from importlib.metadata import version
from typing import TYPE_CHECKING

import pytest
from opentelemetry import propagate, trace
from opentelemetry.context import Context, attach, detach, set_value
from opentelemetry.propagators.composite import CompositePropagator
from opentelemetry.sdk.trace.id_generator import RandomIdGenerator
from opentelemetry.trace import SpanKind, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from yapypl._core import LIBRARY_NAME
from yapypl._handler import HandlerMethod, HandlerRole
from yapypl._tracing import (
    CallSpanInfo,
    SpanAttribute,
    call_span_name,
    carrier_of,
    context_of,
    end_outer_span,
    fail_outer_span,
    mark_feeder_exhausted,
    mark_splitter_parts,
    open_outer_span,
    outer_span_name,
    parent_context,
    root_context,
    run_in_call_span,
    tracer_for,
)

from ..stubs import RaisingProcessor, StubMessage

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator
    from contextlib import AbstractContextManager

    from opentelemetry.propagators.textmap import TextMapPropagator
    from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
    from opentelemetry.trace import Span, SpanContext

    from ..conftest import ProviderAndExporter

PIPELINE_NAME = "chat"
MESSAGE_INDEX = 3
OTHER_MESSAGE_INDEX = 4
HANDLER_NAME = "upper"
HANDLER_DESCRIPTION = "turns a text into upper case"
STAGE_INDEX = 1
CALL_INDEX = 2

# A status description, as the caller of fail_outer_span gives it.
STATUS_DESCRIPTION = "a description from the caller"

# The name of the tracer and of the span of the application, in tests with an application span.
APPLICATION_NAME = "application"

# A value that the application keeps in its current context, as baggage would be kept.
APPLICATION_VALUE_KEY = "test.application.value"
APPLICATION_VALUE = "kept by the application"

# The attribute that an annotate callable of the tests sets on a call span.
ANNOTATION_KEY = "test.annotation"
ANNOTATION_VALUE = "annotated"

# A W3C trace state with one entry.
TRACE_STATE = trace.TraceState([("vendor", "value")])

MESSAGE = StubMessage("some text")
RESULT = StubMessage("the result")

# The exception of a failing handler call, and the index of the call that raises it.
ERROR_TEXT = "the handler failed"
FIRST_CALL = 0

# The numbers of parts that a splitter call returns in the tests.
PART_COUNTS = [3, 0]

# The call span information of a processor's handle() call.
HANDLE_INFO = CallSpanInfo(
    pipeline_name=PIPELINE_NAME,
    role=HandlerRole.PROCESSOR,
    handler_name=HANDLER_NAME,
    description=HANDLER_DESCRIPTION,
    stage_index=STAGE_INDEX,
    method=HandlerMethod.HANDLE,
    call_index=CALL_INDEX,
    message_index=MESSAGE_INDEX,
)

# The call span information of a feeder step, a splitter's handle() and a collector's finish().
PRODUCE_INFO = dataclasses.replace(
    HANDLE_INFO, role=HandlerRole.FEEDER, stage_index=0, method=HandlerMethod.PRODUCE
)
SPLIT_INFO = dataclasses.replace(HANDLE_INFO, role=HandlerRole.SPLITTER)
FINISH_INFO = dataclasses.replace(
    HANDLE_INFO, role=HandlerRole.COLLECTOR, method=HandlerMethod.FINISH, message_index=None
)


class Annotation:
    """An annotate callable that records each call and sets one attribute on the span."""

    def __init__(self) -> None:
        """Start with no call."""
        self.calls: list[tuple[SpanContext, object, bool]] = []

    def __call__(self, span: Span, result: object) -> None:
        """Record the span's context, the result and whether the span records; set the attribute."""
        self.calls.append((span.get_span_context(), result, span.is_recording()))
        span.set_attribute(ANNOTATION_KEY, ANNOTATION_VALUE)


class CallObserver:
    """An invoke that records the current span and the time of each call, and returns RESULT."""

    def __init__(self) -> None:
        """Start with no call."""
        self.current_spans: list[Span] = []
        self.times_ns: list[int] = []

    def __call__(self) -> StubMessage:
        """Record the current span and the time, and return the result."""
        self.current_spans.append(trace.get_current_span())
        self.times_ns.append(time.time_ns())
        return RESULT


def give_result() -> StubMessage:
    """Return RESULT: the invoke of a handler call that returns."""
    return RESULT


def mark_exhausted(span: Span, result: object) -> None:
    """Mark the feeder as exhausted on the span, whatever the result: an annotate callable."""
    mark_feeder_exhausted(span)


def application_span(provider: TracerProvider) -> AbstractContextManager[Span]:
    """Start a span of the application through the provider, and make it current."""
    return provider.get_tracer(APPLICATION_NAME).start_as_current_span(APPLICATION_NAME)


@contextmanager
def application_value() -> Generator[None]:
    """Make current a context that also holds a value of the application, then restore it."""
    token = attach(set_value(APPLICATION_VALUE_KEY, APPLICATION_VALUE))
    try:
        yield
    finally:
        detach(token)


def context_of_finished(span: ReadableSpan) -> SpanContext:
    """Return the span context of a finished span."""
    context = span.get_span_context()
    assert context is not None
    return context


def use_the_span_functions(provider: TracerProvider) -> tuple[SpanContext, SpanContext]:
    """Use every span function once, as a run of a pipeline does.

    Return the context of the outer span and the context that its carrier gives back.
    """
    tracer = tracer_for(provider)
    outer = open_outer_span(tracer, PIPELINE_NAME, MESSAGE_INDEX)
    carrier = carrier_of(outer)
    run_in_call_span(tracer, PRODUCE_INFO, context_of(outer), give_result, mark_exhausted)
    end_outer_span(outer, exhausted=True)
    run_in_call_span(
        tracer, SPLIT_INFO, parent_context(carrier), lambda: (MESSAGE,), mark_splitter_parts
    )
    run_in_call_span(tracer, FINISH_INFO, root_context(), give_result, None)
    fail_outer_span(open_outer_span(tracer, PIPELINE_NAME, OTHER_MESSAGE_INDEX), STATUS_DESCRIPTION)
    remote = trace.get_current_span(parent_context(carrier)).get_span_context()
    return outer.get_span_context(), remote


@pytest.fixture
def silent_global_propagator() -> Iterator[TextMapPropagator]:
    """Replace the global propagator with one that writes and reads nothing; restore it after."""
    original = propagate.get_global_textmap()
    silent = CompositePropagator([])
    propagate.set_global_textmap(silent)
    try:
        yield silent
    finally:
        propagate.set_global_textmap(original)


def test_span_attribute_holds_exactly_the_ten_keys_in_order() -> None:
    assert list(SpanAttribute) == [
        SpanAttribute.PIPELINE_NAME,
        SpanAttribute.MESSAGE_INDEX,
        SpanAttribute.HANDLER_ROLE,
        SpanAttribute.HANDLER_NAME,
        SpanAttribute.HANDLER_DESCRIPTION,
        SpanAttribute.HANDLER_METHOD,
        SpanAttribute.STAGE_INDEX,
        SpanAttribute.CALL_INDEX,
        SpanAttribute.SPLITTER_PARTS,
        SpanAttribute.FEEDER_EXHAUSTED,
    ]


@pytest.mark.parametrize("member", list(SpanAttribute))
def test_an_attribute_key_is_the_library_name_and_the_member_name_in_dotted_lower_case(
    member: SpanAttribute,
) -> None:
    assert member.value == f"{LIBRARY_NAME}.{member.name.lower().replace('_', '.')}"


def test_outer_span_name_is_message_and_the_pipeline_name() -> None:
    assert outer_span_name(PIPELINE_NAME) == f"message {PIPELINE_NAME}"


@pytest.mark.parametrize("role", list(HandlerRole))
def test_call_span_name_is_the_handler_role_and_the_handler_name(role: HandlerRole) -> None:
    assert call_span_name(role, HANDLER_NAME) == f"{role} {HANDLER_NAME}"


def test_tracer_for_gives_the_tracer_of_the_library_name_and_its_installed_version(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter

    end_outer_span(open_outer_span(tracer_for(provider), PIPELINE_NAME, MESSAGE_INDEX))
    (span,) = exporter.get_finished_spans()

    assert span.instrumentation_scope is not None
    assert span.instrumentation_scope.name == LIBRARY_NAME
    assert span.instrumentation_scope.version == version(LIBRARY_NAME)


def test_an_outer_span_is_the_root_of_a_new_trace_even_inside_an_application_span(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter

    with application_span(provider) as application:
        end_outer_span(open_outer_span(tracer_for(provider), PIPELINE_NAME, MESSAGE_INDEX))
        (span,) = exporter.get_finished_spans()

    assert span.name == outer_span_name(PIPELINE_NAME)
    assert span.kind is SpanKind.INTERNAL
    assert span.parent is None
    assert context_of_finished(span).trace_id != application.get_span_context().trace_id
    assert span.attributes == {
        SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
        SpanAttribute.MESSAGE_INDEX: MESSAGE_INDEX,
    }
    assert span.status.status_code is StatusCode.UNSET


def test_two_outer_spans_are_the_roots_of_two_traces(span_exporter: ProviderAndExporter) -> None:
    provider, _ = span_exporter
    tracer = tracer_for(provider)

    with application_span(provider):
        first = open_outer_span(tracer, PIPELINE_NAME, MESSAGE_INDEX)
        second = open_outer_span(tracer, PIPELINE_NAME, OTHER_MESSAGE_INDEX)
    end_outer_span(first)
    end_outer_span(second)

    assert first.get_span_context().trace_id != second.get_span_context().trace_id


def test_end_outer_span_of_an_exhausted_feeder_marks_it_and_ends_with_unset(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter

    outer = open_outer_span(tracer_for(provider), PIPELINE_NAME, MESSAGE_INDEX)
    end_outer_span(outer, exhausted=True)
    (span,) = exporter.get_finished_spans()

    assert span.attributes == {
        SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
        SpanAttribute.MESSAGE_INDEX: MESSAGE_INDEX,
        SpanAttribute.FEEDER_EXHAUSTED: True,
    }
    assert span.status.status_code is StatusCode.UNSET


def test_fail_outer_span_ends_it_with_error_and_the_given_description(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter

    outer = open_outer_span(tracer_for(provider), PIPELINE_NAME, MESSAGE_INDEX)
    fail_outer_span(outer, STATUS_DESCRIPTION)
    (span,) = exporter.get_finished_spans()

    assert span.status.status_code is StatusCode.ERROR
    assert span.status.description == STATUS_DESCRIPTION


def test_carrier_of_writes_w3c_trace_context_that_parent_context_reads_back(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, _ = span_exporter
    outer = open_outer_span(tracer_for(provider), PIPELINE_NAME, MESSAGE_INDEX)
    outer_context = outer.get_span_context()

    carrier = carrier_of(outer)
    remote = trace.get_current_span(parent_context(carrier)).get_span_context()
    end_outer_span(outer)

    assert len(carrier) == 1
    assert set(carrier) <= TraceContextTextMapPropagator().fields
    assert remote.is_remote
    assert remote.trace_id == outer_context.trace_id
    assert remote.span_id == outer_context.span_id
    assert remote.trace_flags == outer_context.trace_flags


def test_a_carrier_keeps_the_trace_state_of_its_span() -> None:
    ids = RandomIdGenerator()
    span = trace.NonRecordingSpan(
        trace.SpanContext(
            ids.generate_trace_id(),
            ids.generate_span_id(),
            is_remote=False,
            trace_flags=trace.TraceFlags(trace.TraceFlags.SAMPLED),
            trace_state=TRACE_STATE,
        )
    )

    carrier = carrier_of(span)
    remote = trace.get_current_span(parent_context(carrier)).get_span_context()

    assert set(carrier) == TraceContextTextMapPropagator().fields
    assert remote.trace_state == TRACE_STATE


def test_the_contexts_take_nothing_from_the_current_context_of_the_application(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, _ = span_exporter
    outer = open_outer_span(tracer_for(provider), PIPELINE_NAME, MESSAGE_INDEX)
    outer_context = outer.get_span_context()
    carrier = carrier_of(outer)

    with application_span(provider), application_value():
        from_carrier = parent_context(carrier)
        from_empty_carrier = parent_context({})
        root = root_context()
        of_outer = context_of(outer)
    end_outer_span(outer)

    (remote_span,) = from_carrier.values()
    remote = trace.get_current_span(from_carrier).get_span_context()
    assert remote_span is trace.get_current_span(from_carrier)
    assert (remote.trace_id, remote.span_id) == (outer_context.trace_id, outer_context.span_id)
    assert trace.get_current_span(from_empty_carrier) is trace.INVALID_SPAN
    assert from_empty_carrier == Context()
    assert trace.get_current_span(root) is trace.INVALID_SPAN
    assert root == Context()
    assert list(of_outer.values()) == [outer]
    assert trace.get_current_span(of_outer) is outer


def test_the_span_functions_leave_the_global_propagator_unchanged(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, _ = span_exporter
    original = propagate.get_global_textmap()

    outer_context, remote = use_the_span_functions(provider)

    assert propagate.get_global_textmap() is original
    assert (remote.trace_id, remote.span_id) == (outer_context.trace_id, outer_context.span_id)


def test_the_carrier_round_trips_while_the_global_propagator_writes_and_reads_nothing(
    span_exporter: ProviderAndExporter, silent_global_propagator: TextMapPropagator
) -> None:
    provider, _ = span_exporter

    outer_context, remote = use_the_span_functions(provider)

    assert propagate.get_global_textmap() is silent_global_propagator
    assert (remote.trace_id, remote.span_id) == (outer_context.trace_id, outer_context.span_id)


def test_a_call_span_is_a_child_of_the_given_context_with_the_attributes_of_its_call(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    tracer = tracer_for(provider)
    outer = open_outer_span(tracer, PIPELINE_NAME, MESSAGE_INDEX)

    with application_span(provider):
        result = run_in_call_span(tracer, HANDLE_INFO, context_of(outer), give_result, None)
        (span,) = exporter.get_finished_spans()
    end_outer_span(outer)

    assert result is RESULT
    assert span.name == call_span_name(HANDLE_INFO.role, HANDLE_INFO.handler_name)
    assert span.kind is SpanKind.INTERNAL
    assert span.parent == outer.get_span_context()
    assert context_of_finished(span).trace_id == outer.get_span_context().trace_id
    assert span.attributes == {
        SpanAttribute.PIPELINE_NAME: HANDLE_INFO.pipeline_name,
        SpanAttribute.HANDLER_ROLE: HANDLE_INFO.role,
        SpanAttribute.HANDLER_NAME: HANDLE_INFO.handler_name,
        SpanAttribute.HANDLER_DESCRIPTION: HANDLE_INFO.description,
        SpanAttribute.STAGE_INDEX: HANDLE_INFO.stage_index,
        SpanAttribute.HANDLER_METHOD: HANDLE_INFO.method,
        SpanAttribute.CALL_INDEX: HANDLE_INFO.call_index,
        SpanAttribute.MESSAGE_INDEX: HANDLE_INFO.message_index,
    }
    assert span.status.status_code is StatusCode.UNSET


def test_a_call_span_in_the_context_of_a_carrier_is_a_child_of_the_outer_span(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    tracer = tracer_for(provider)
    outer = open_outer_span(tracer, PIPELINE_NAME, MESSAGE_INDEX)
    outer_context = outer.get_span_context()
    carrier = carrier_of(outer)
    end_outer_span(outer)

    with application_span(provider):
        run_in_call_span(tracer, HANDLE_INFO, parent_context(carrier), give_result, None)
        (_, span) = exporter.get_finished_spans()

    assert span.parent is not None
    assert (span.parent.trace_id, span.parent.span_id) == (
        outer_context.trace_id,
        outer_context.span_id,
    )


def test_a_finish_call_span_in_the_root_context_is_a_trace_root_without_a_message_index(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter

    with application_span(provider):
        run_in_call_span(tracer_for(provider), FINISH_INFO, root_context(), give_result, None)
        (span,) = exporter.get_finished_spans()

    assert span.name == call_span_name(FINISH_INFO.role, FINISH_INFO.handler_name)
    assert span.parent is None
    assert span.attributes == {
        SpanAttribute.PIPELINE_NAME: FINISH_INFO.pipeline_name,
        SpanAttribute.HANDLER_ROLE: FINISH_INFO.role,
        SpanAttribute.HANDLER_NAME: FINISH_INFO.handler_name,
        SpanAttribute.HANDLER_DESCRIPTION: FINISH_INFO.description,
        SpanAttribute.STAGE_INDEX: FINISH_INFO.stage_index,
        SpanAttribute.HANDLER_METHOD: FINISH_INFO.method,
        SpanAttribute.CALL_INDEX: FINISH_INFO.call_index,
    }


def test_the_call_span_is_current_inside_invoke_and_covers_the_call(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    observer = CallObserver()

    with application_span(provider) as application:
        run_in_call_span(tracer_for(provider), HANDLE_INFO, root_context(), observer, None)
        current_after_the_call = trace.get_current_span()
        (span,) = exporter.get_finished_spans()

    (current,) = observer.current_spans
    (time_of_the_call,) = observer.times_ns
    assert current.get_span_context() == context_of_finished(span)
    assert current_after_the_call is application
    assert span.start_time is not None
    assert span.end_time is not None
    assert span.start_time <= time_of_the_call <= span.end_time


def test_annotate_is_called_once_with_the_span_and_the_result_before_the_span_ends(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    annotation = Annotation()

    run_in_call_span(tracer_for(provider), HANDLE_INFO, root_context(), give_result, annotation)
    (span,) = exporter.get_finished_spans()

    assert annotation.calls == [(context_of_finished(span), RESULT, True)]
    assert span.attributes is not None
    assert span.attributes.get(ANNOTATION_KEY) == ANNOTATION_VALUE


def test_a_failing_call_records_the_exception_ends_with_error_and_re_raises(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    error = ValueError(ERROR_TEXT)
    processor = RaisingProcessor(
        FIRST_CALL, error, name=HANDLER_NAME, description=HANDLER_DESCRIPTION
    )
    annotation = Annotation()

    with pytest.raises(ValueError) as raised:
        run_in_call_span(
            tracer_for(provider),
            HANDLE_INFO,
            root_context(),
            partial(processor.handle, MESSAGE),
            annotation,
        )
    (span,) = exporter.get_finished_spans()
    (event,) = span.events
    last_lines = "".join(traceback.format_exception_only(error))

    assert raised.value is error
    assert span.status.status_code is StatusCode.ERROR
    assert event.attributes is not None
    assert str(error) in event.attributes.values()
    assert type(error).__name__ in event.attributes.values()
    assert any(
        isinstance(value, str) and value.endswith(last_lines) and len(value) > len(last_lines)
        for value in event.attributes.values()
    )
    assert annotation.calls == []


@pytest.mark.parametrize("count", PART_COUNTS)
def test_mark_splitter_parts_sets_the_number_of_parts(
    span_exporter: ProviderAndExporter, count: int
) -> None:
    provider, exporter = span_exporter
    parts = (MESSAGE,) * count

    run_in_call_span(
        tracer_for(provider), SPLIT_INFO, root_context(), lambda: parts, mark_splitter_parts
    )
    (span,) = exporter.get_finished_spans()

    assert span.attributes is not None
    assert span.attributes.get(SpanAttribute.SPLITTER_PARTS) == count


def test_mark_feeder_exhausted_sets_feeder_exhausted(span_exporter: ProviderAndExporter) -> None:
    provider, exporter = span_exporter

    run_in_call_span(
        tracer_for(provider), PRODUCE_INFO, root_context(), give_result, mark_exhausted
    )
    (span,) = exporter.get_finished_spans()

    assert span.attributes is not None
    assert span.attributes.get(SpanAttribute.FEEDER_EXHAUSTED) is True


def test_without_an_sdk_no_span_records_and_a_call_returns_its_result() -> None:
    tracer = tracer_for(trace.NoOpTracerProvider())
    observer = CallObserver()

    outer = open_outer_span(tracer, PIPELINE_NAME, MESSAGE_INDEX)
    carrier = carrier_of(outer)
    result = run_in_call_span(tracer, HANDLE_INFO, parent_context(carrier), observer, None)
    end_outer_span(outer, exhausted=True)
    failed = open_outer_span(tracer, PIPELINE_NAME, OTHER_MESSAGE_INDEX)
    fail_outer_span(failed, STATUS_DESCRIPTION)

    assert not outer.is_recording()
    assert not failed.is_recording()
    assert carrier == {}
    assert result is RESULT
    assert [span.is_recording() for span in observer.current_spans] == [False]


def test_without_an_sdk_a_failing_call_re_raises_its_exception() -> None:
    error = ValueError(ERROR_TEXT)
    processor = RaisingProcessor(
        FIRST_CALL, error, name=HANDLER_NAME, description=HANDLER_DESCRIPTION
    )

    with pytest.raises(ValueError) as raised:
        run_in_call_span(
            tracer_for(trace.NoOpTracerProvider()),
            HANDLE_INFO,
            root_context(),
            partial(processor.handle, MESSAGE),
            None,
        )

    assert raised.value is error
