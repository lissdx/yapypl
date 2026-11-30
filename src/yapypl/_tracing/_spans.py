"""The outer span, the W3C carrier and the call span."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from opentelemetry.context import Context
from opentelemetry.trace import SpanKind, Status, StatusCode, set_span_in_context
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from ._names import SpanAttribute, call_span_name, outer_span_name

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sized

    from opentelemetry.trace import Span, Tracer
    from opentelemetry.util.types import AttributeValue

# Writes and reads the W3C Trace Context of a carrier. The global propagator is never used.
_PROPAGATOR = TraceContextTextMapPropagator()


def open_outer_span(tracer: Tracer, pipeline_name: str, message_index: int) -> Span:
    """Start the outer span of one feeder step as the root of a new trace.

    The span is a root even when an application span is current.
    """
    return tracer.start_span(
        outer_span_name(pipeline_name),
        context=Context(),
        kind=SpanKind.INTERNAL,
        attributes={
            SpanAttribute.PIPELINE_NAME: pipeline_name,
            SpanAttribute.MESSAGE_INDEX: message_index,
        },
    )


def context_of(span: Span) -> Context:
    """Return a context that holds the span and nothing else."""
    return set_span_in_context(span, Context())


def carrier_of(span: Span) -> dict[str, str]:
    """Return a new carrier with the W3C Trace Context of the span."""
    carrier: dict[str, str] = {}
    _PROPAGATOR.inject(carrier, context=context_of(span))
    return carrier


def end_outer_span(span: Span, *, exhausted: bool = False) -> None:
    """End an outer span with the status ``UNSET``; first mark an exhausted feeder on it."""
    if exhausted:
        mark_feeder_exhausted(span)
    span.end()


def fail_outer_span(span: Span, description: str) -> None:
    """End an outer span with the status ``ERROR`` and the caller's description."""
    span.set_status(Status(StatusCode.ERROR, description))
    span.end()


def parent_context(carrier: Mapping[str, str]) -> Context:
    """Return a context that holds the span of a carrier, read into an empty context.

    The current context is never used. A carrier without a span gives a context without one.
    """
    return _PROPAGATOR.extract(carrier, context=Context())


def root_context() -> Context:
    """Return an empty context: a span started in it is the root of a new trace."""
    return Context()


@dataclass(frozen=True, slots=True)
class CallSpanInfo:
    """What the call span of one handler call records about the call."""

    pipeline_name: str
    role: str
    handler_name: str
    description: str
    stage_index: int
    method: str
    call_index: int
    message_index: int | None

    def attributes(self) -> dict[str, AttributeValue]:
        """Return the attributes of the call span; the message index only when there is one."""
        attributes: dict[str, AttributeValue] = {
            SpanAttribute.PIPELINE_NAME: self.pipeline_name,
            SpanAttribute.HANDLER_ROLE: self.role,
            SpanAttribute.HANDLER_NAME: self.handler_name,
            SpanAttribute.HANDLER_DESCRIPTION: self.description,
            SpanAttribute.STAGE_INDEX: self.stage_index,
            SpanAttribute.HANDLER_METHOD: self.method,
            SpanAttribute.CALL_INDEX: self.call_index,
        }
        if self.message_index is not None:
            attributes[SpanAttribute.MESSAGE_INDEX] = self.message_index
        return attributes


def run_in_call_span[T](
    tracer: Tracer,
    info: CallSpanInfo,
    parent: Context,
    invoke: Callable[[], T],
    annotate: Callable[[Span, T], None] | None,
) -> T:
    """Run ``invoke`` in a new call span that is current while it runs; return its result.

    The span is a child of the span of ``parent``. It starts right before the call and ends right
    after it. When the call returns, ``annotate`` gets the span and the result before the span
    ends. When the call raises, the span records the exception and ends with the status
    ``ERROR``, and the exception propagates.
    """
    with tracer.start_as_current_span(
        call_span_name(info.role, info.handler_name),
        context=parent,
        kind=SpanKind.INTERNAL,
        attributes=info.attributes(),
    ) as span:
        result = invoke()
        if annotate is not None:
            annotate(span, result)
        return result


def mark_splitter_parts(span: Span, parts: Sized) -> None:
    """Set the number of parts that a splitter call returned on its call span."""
    span.set_attribute(SpanAttribute.SPLITTER_PARTS, len(parts))


def mark_feeder_exhausted(span: Span) -> None:
    """Mark on a span that the feeder's iterator was exhausted."""
    span.set_attribute(SpanAttribute.FEEDER_EXHAUSTED, True)
