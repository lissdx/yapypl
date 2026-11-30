"""format_span: one readable line per finished span, and its line fields."""

import os
from enum import StrEnum
from typing import TYPE_CHECKING

from opentelemetry.trace import StatusCode

from .._core import log_line
from ._names import SpanAttribute

if TYPE_CHECKING:
    from opentelemetry.sdk.trace import ReadableSpan

DURATION_FORMAT = ".3f"
_NANOSECONDS_PER_MILLISECOND = 1_000_000


class LineField(StrEnum):
    """The fields a readable span line may contain."""

    ROLE = "role"
    HANDLER = "handler"
    STAGE = "stage"
    MESSAGE = "message"
    PIPELINE = "pipeline"
    SPAN = "span"
    DURATION_MS = "duration_ms"
    STATUS = "status"


def format_span(span: ReadableSpan) -> str:
    """Return one log line of span metadata, suitable for an application's console exporter.

    Only the fields of a call, outer or application span are shown. Application attributes,
    events and status descriptions never enter the line. The SDK is needed only by callers.
    """
    attributes = span.attributes or {}
    fields: list[tuple[str, object]]
    if SpanAttribute.HANDLER_ROLE in attributes:
        fields = [
            (LineField.ROLE, attributes[SpanAttribute.HANDLER_ROLE]),
            (LineField.HANDLER, attributes[SpanAttribute.HANDLER_NAME]),
            (LineField.STAGE, attributes[SpanAttribute.STAGE_INDEX]),
        ]
        if SpanAttribute.MESSAGE_INDEX in attributes:
            fields.append((LineField.MESSAGE, attributes[SpanAttribute.MESSAGE_INDEX]))
    elif SpanAttribute.PIPELINE_NAME in attributes:
        fields = [
            (LineField.PIPELINE, attributes[SpanAttribute.PIPELINE_NAME]),
            (LineField.MESSAGE, attributes[SpanAttribute.MESSAGE_INDEX]),
        ]
    else:
        fields = [(LineField.SPAN, span.name)]

    if span.start_time is not None and span.end_time is not None:
        duration_ms = (span.end_time - span.start_time) / _NANOSECONDS_PER_MILLISECOND
        fields.append((LineField.DURATION_MS, format(duration_ms, DURATION_FORMAT)))
    if span.status.status_code is StatusCode.ERROR:
        fields.append((LineField.STATUS, StatusCode.ERROR.name))
    return log_line(fields) + os.linesep
