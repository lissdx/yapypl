"""Tests of readable span lines, their privacy, and optional SDK use."""

import os
import subprocess
import sys
from io import StringIO
from typing import TYPE_CHECKING

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SpanExportResult
from opentelemetry.trace import Status, StatusCode

from yapypl._core import LIBRARY_NAME, log_line
from yapypl._handler import HandlerMethod, HandlerRole
from yapypl._tracing import SpanAttribute, call_span_name, outer_span_name
from yapypl._tracing._format import DURATION_FORMAT, LineField, format_span

if TYPE_CHECKING:
    from ..conftest import ProviderAndExporter

PIPELINE_NAME = "chat"
HANDLER_NAME = "upper"
APPLICATION_NAME = "application"
STAGE_INDEX = 2
MESSAGE_INDEX = 7
START_TIME = 1_000_000_000
END_TIME = START_TIME + 1_234_567
DURATION_MS = 1.234567
APPLICATION_ATTRIBUTE = "example.order.id"
PRIVATE_VALUE = "private application data"
SDK_MODULE = "opentelemetry.sdk"
IMPORT_TIMEOUT_SECONDS = 10

CALL_ATTRIBUTES: dict[str, str | int] = {
    SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
    SpanAttribute.HANDLER_ROLE: HandlerRole.PROCESSOR,
    SpanAttribute.HANDLER_NAME: HANDLER_NAME,
    SpanAttribute.HANDLER_DESCRIPTION: PRIVATE_VALUE,
    SpanAttribute.HANDLER_METHOD: HandlerMethod.HANDLE,
    SpanAttribute.STAGE_INDEX: STAGE_INDEX,
    SpanAttribute.CALL_INDEX: 3,
    SpanAttribute.MESSAGE_INDEX: MESSAGE_INDEX,
}
CALL_FIELDS: tuple[tuple[LineField, object], ...] = (
    (LineField.ROLE, HandlerRole.PROCESSOR),
    (LineField.HANDLER, HANDLER_NAME),
    (LineField.STAGE, STAGE_INDEX),
    (LineField.MESSAGE, MESSAGE_INDEX),
)
FINISH_ATTRIBUTES: dict[str, str | int] = {
    key: value for key, value in CALL_ATTRIBUTES.items() if key is not SpanAttribute.MESSAGE_INDEX
} | {
    SpanAttribute.HANDLER_ROLE: HandlerRole.COLLECTOR,
    SpanAttribute.HANDLER_METHOD: HandlerMethod.FINISH,
}
FINISH_FIELDS = (
    (LineField.ROLE, HandlerRole.COLLECTOR),
    (LineField.HANDLER, HANDLER_NAME),
    (LineField.STAGE, STAGE_INDEX),
)
OUTER_ATTRIBUTES: dict[str, str | int] = {
    SpanAttribute.PIPELINE_NAME: PIPELINE_NAME,
    SpanAttribute.MESSAGE_INDEX: MESSAGE_INDEX,
}
OUTER_FIELDS = ((LineField.PIPELINE, PIPELINE_NAME), (LineField.MESSAGE, MESSAGE_INDEX))
APPLICATION_FIELDS = ((LineField.SPAN, APPLICATION_NAME),)

# The attributes, not the name, select the line's fields. Calls also have a pipeline name,
# so these cases require the handler role to take precedence over that name.
SPAN_CASES: list[tuple[str, dict[str, str | int], tuple[tuple[LineField, object], ...]]] = [
    (call_span_name(HandlerRole.PROCESSOR, HANDLER_NAME), CALL_ATTRIBUTES, CALL_FIELDS),
    (call_span_name(HandlerRole.COLLECTOR, HANDLER_NAME), FINISH_ATTRIBUTES, FINISH_FIELDS),
    (outer_span_name(PIPELINE_NAME), OUTER_ATTRIBUTES, OUTER_FIELDS),
    (APPLICATION_NAME, {}, APPLICATION_FIELDS),
]


def exported_span(
    span_exporter: ProviderAndExporter,
    name: str,
    attributes: dict[str, str | int],
    status: StatusCode = StatusCode.UNSET,
    *,
    start_time: int = START_TIME,
    end_time: int = END_TIME,
) -> ReadableSpan:
    """Finish one span at explicit timestamps and retrieve it from the fixture's exporter."""
    provider, exporter = span_exporter
    span = provider.get_tracer(APPLICATION_NAME).start_span(
        name, attributes=attributes, start_time=start_time
    )
    span.set_attribute(APPLICATION_ATTRIBUTE, PRIVATE_VALUE)
    span.record_exception(ValueError(PRIVATE_VALUE))
    span.set_status(Status(status, PRIVATE_VALUE if status is StatusCode.ERROR else None))
    span.end(end_time=end_time)
    return exporter.get_finished_spans()[-1]


def test_line_fields_have_exactly_the_owned_names_and_values() -> None:
    assert {member.name: member.value for member in LineField} == {
        "ROLE": "role",
        "HANDLER": "handler",
        "STAGE": "stage",
        "MESSAGE": "message",
        "PIPELINE": "pipeline",
        "SPAN": "span",
        "DURATION_MS": "duration_ms",
        "STATUS": "status",
    }


def test_duration_format_has_three_decimal_places() -> None:
    assert DURATION_FORMAT == ".3f"


@pytest.mark.parametrize(("name", "attributes", "fields"), SPAN_CASES)
@pytest.mark.parametrize("status", list(StatusCode))
def test_each_kind_has_only_its_ordered_fields_duration_and_error_status(
    span_exporter: ProviderAndExporter,
    name: str,
    attributes: dict[str, str | int],
    fields: tuple[tuple[LineField, object], ...],
    status: StatusCode,
) -> None:
    span = exported_span(span_exporter, name, attributes, status)
    expected = [*fields, (LineField.DURATION_MS, format(DURATION_MS, DURATION_FORMAT))]
    if status is StatusCode.ERROR:
        expected.append((LineField.STATUS, StatusCode.ERROR.name))

    line = format_span(span)

    assert line == log_line(expected) + os.linesep
    assert PRIVATE_VALUE not in line
    assert APPLICATION_ATTRIBUTE not in line
    assert line.splitlines() == [line.removesuffix(os.linesep)]


@pytest.mark.parametrize(
    ("start_time", "end_time", "written"),
    [(0, 0, "0.000"), (0, 999, "0.001"), (1_000_000, 2_234_567, "1.235")],
)
def test_duration_uses_nanoseconds_and_rounds_milliseconds_to_three_places(
    span_exporter: ProviderAndExporter, start_time: int, end_time: int, written: str
) -> None:
    span = exported_span(
        span_exporter, APPLICATION_NAME, {}, start_time=start_time, end_time=end_time
    )

    assert (
        format_span(span)
        == log_line([*APPLICATION_FIELDS, (LineField.DURATION_MS, written)]) + os.linesep
    )


@pytest.mark.parametrize(
    ("start_time", "end_time"), [(None, END_TIME), (START_TIME, None), (None, None)]
)
def test_missing_either_timestamp_omits_duration(
    span_exporter: ProviderAndExporter, start_time: int | None, end_time: int | None
) -> None:
    finished = exported_span(span_exporter, APPLICATION_NAME, {}, StatusCode.ERROR)
    # Exported spans always have both times; a readable copy exercises the optional-time contract.
    incomplete = ReadableSpan(
        finished.name,
        attributes=finished.attributes,
        status=finished.status,
        start_time=start_time,
        end_time=end_time,
    )

    assert (
        format_span(incomplete)
        == log_line([*APPLICATION_FIELDS, (LineField.STATUS, StatusCode.ERROR.name)]) + os.linesep
    )


@pytest.mark.parametrize(
    "identifying_attribute", [SpanAttribute.HANDLER_ROLE, SpanAttribute.PIPELINE_NAME]
)
def test_classification_uses_attribute_presence_even_for_empty_values(
    span_exporter: ProviderAndExporter, identifying_attribute: SpanAttribute
) -> None:
    attributes = (
        CALL_ATTRIBUTES.copy()
        if identifying_attribute is SpanAttribute.HANDLER_ROLE
        else OUTER_ATTRIBUTES.copy()
    )
    attributes[identifying_attribute] = ""
    fields = list(
        CALL_FIELDS if identifying_attribute is SpanAttribute.HANDLER_ROLE else OUTER_FIELDS
    )
    fields[0] = (fields[0][0], "")
    span = exported_span(span_exporter, APPLICATION_NAME, attributes)

    assert (
        format_span(span)
        == log_line([*fields, (LineField.DURATION_MS, format(DURATION_MS, DURATION_FORMAT))])
        + os.linesep
    )


@pytest.mark.parametrize("name", ['load file=x"y\\z', "load\nfile\r\t\x1b[2J\u2028end"])
@pytest.mark.parametrize("field", [LineField.HANDLER, LineField.PIPELINE, LineField.SPAN])
def test_names_use_log_line_escaping_and_cannot_add_a_terminal_line(
    span_exporter: ProviderAndExporter, name: str, field: LineField
) -> None:
    attributes: dict[str, str | int] = {}
    span_name = APPLICATION_NAME
    if field is LineField.HANDLER:
        attributes = CALL_ATTRIBUTES | {SpanAttribute.HANDLER_NAME: name}
        fields = [(key, name if key is field else value) for key, value in CALL_FIELDS]
    elif field is LineField.PIPELINE:
        attributes = OUTER_ATTRIBUTES | {SpanAttribute.PIPELINE_NAME: name}
        fields = [(key, name if key is field else value) for key, value in OUTER_FIELDS]
    else:
        span_name = name
        fields = [(field, name)]
    span = exported_span(span_exporter, span_name, attributes)

    line = format_span(span)

    assert (
        line
        == log_line([*fields, (LineField.DURATION_MS, format(DURATION_MS, DURATION_FORMAT))])
        + os.linesep
    )
    assert line.splitlines() == [line.removesuffix(os.linesep)]
    assert line.removesuffix(os.linesep).isprintable()


def test_console_span_exporter_writes_exactly_one_formatted_line_per_finished_span(
    span_exporter: ProviderAndExporter,
) -> None:
    spans = [exported_span(span_exporter, name, attributes) for name, attributes, _ in SPAN_CASES]
    output = StringIO()
    exporter = ConsoleSpanExporter(out=output, formatter=format_span)
    try:
        result = exporter.export(spans)
    finally:
        exporter.shutdown()

    assert result is SpanExportResult.SUCCESS
    assert output.getvalue() == "".join(format_span(span) for span in spans)
    assert len(output.getvalue().splitlines()) == len(spans)


def test_a_fresh_package_import_needs_no_sdk_and_configures_no_exporter() -> None:
    script = """
import importlib
import sys
from opentelemetry import propagate, trace

sdk_module, package_name, formatter_name = sys.argv[1:]
provider = trace.get_tracer_provider()
propagator = propagate.get_global_textmap()
assert not any(name == sdk_module or name.startswith(sdk_module + ".") for name in sys.modules)
sys.modules[sdk_module] = None
package = importlib.import_module(package_name)
assert callable(getattr(package, formatter_name))
assert trace.get_tracer_provider() is provider
assert propagate.get_global_textmap() is propagator
assert not any(name.startswith(sdk_module + ".") for name in sys.modules)
"""
    completed = subprocess.run(
        [sys.executable, "-c", script, SDK_MODULE, LIBRARY_NAME, format_span.__name__],
        capture_output=True,
        text=True,
        timeout=IMPORT_TIMEOUT_SECONDS,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == completed.stderr == ""
