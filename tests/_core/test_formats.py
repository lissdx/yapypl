"""Tests of the message formats: the common format, the four kinds and the log line values."""

import json

import pytest

from yapypl._core import (
    LIBRARY_NAME,
    MessageKind,
    error_message,
    format_message,
    log_line,
    output_message,
    quoted,
    warning_message,
)

BODY = "body"
TEXT = "some text"
FIELD_KEY = "span"

# Values that a log line writes as their text, without quotes.
PLAIN_VALUES: list[object] = ["upper", 1, 0.214, "вопросы", "it's"]

# Values that need quotes, each with the JSON string that a log line writes for it.
# A non-printable character is given by its name or its code point, never as the character itself.
QUOTED_VALUES: dict[str, str] = {
    "two words": '"two words"',
    "a=b": '"a=b"',
    'say "hi"': '"say \\"hi\\""',
    "a\\b": '"a\\\\b"',
    "мой вопрос": '"мой вопрос"',
    "load\N{LINE FEED}file\N{ESCAPE}[2J": '"load\\nfile\\u001b[2J"',
    "a\N{CARRIAGE RETURN}b": '"a\\rb"',
    "a\N{CHARACTER TABULATION}b": '"a\\tb"',
    "a\N{BACKSPACE}b": '"a\\u0008b"',
    "a\N{FORM FEED}b": '"a\\u000cb"',
    "a\N{DELETE}b": '"a\\u007fb"',
    "a\N{CONTROL SEQUENCE INTRODUCER}b": '"a\\u009bb"',
    "a\N{LINE SEPARATOR}b": '"a\\u2028b"',
    "a\N{PARAGRAPH SEPARATOR}b": '"a\\u2029b"',
    "a\N{RIGHT-TO-LEFT OVERRIDE}b": '"a\\u202eb"',
    "a\N{NO-BREAK SPACE}b": '"a\\u00a0b"',
    f"a{chr(0xD800)}b": '"a\\ud800b"',
    "a\N{LANGUAGE TAG}b": '"a\\udb40\\udc01b"',
}


def info_line(body: str) -> str:
    """Return the log line that has this body: the common format with the info kind."""
    return format_message(MessageKind.INFO, body)


def line_of_value(written: str) -> str:
    """Return the log line of the one field ``FIELD_KEY`` whose value is written this way."""
    return info_line(f"{FIELD_KEY}={written}")


def test_message_kind_holds_exactly_the_four_kinds() -> None:
    assert list(MessageKind) == [
        MessageKind.ERROR,
        MessageKind.WARNING,
        MessageKind.INFO,
        MessageKind.OUTPUT,
    ]


@pytest.mark.parametrize("kind", list(MessageKind))
def test_message_kind_label_is_the_name_of_the_kind(kind: MessageKind) -> None:
    assert kind.value == kind.name


@pytest.mark.parametrize("kind", list(MessageKind))
def test_format_message_builds_the_common_format(kind: MessageKind) -> None:
    assert format_message(kind, BODY) == f"[{LIBRARY_NAME}] {kind.value} {BODY}"


def test_error_message_uses_the_error_kind() -> None:
    assert error_message(TEXT) == format_message(MessageKind.ERROR, TEXT)


def test_warning_message_uses_the_warning_kind() -> None:
    assert warning_message(TEXT) == format_message(MessageKind.WARNING, TEXT)


def test_output_message_uses_the_output_kind() -> None:
    assert output_message(TEXT) == format_message(MessageKind.OUTPUT, TEXT)


def test_log_line_uses_the_info_kind_and_joins_fields_with_single_spaces() -> None:
    line = log_line([("role", "processor"), ("stage", 1)])

    assert line == info_line("role=processor stage=1")


@pytest.mark.parametrize("value", PLAIN_VALUES)
def test_log_line_writes_a_plain_value_as_its_text(value: object) -> None:
    assert log_line([(FIELD_KEY, value)]) == line_of_value(str(value))


@pytest.mark.parametrize(("value", "written"), QUOTED_VALUES.items())
def test_log_line_writes_a_value_that_needs_quotes_as_a_json_string(
    value: str, written: str
) -> None:
    assert log_line([(FIELD_KEY, value)]) == line_of_value(written)


@pytest.mark.parametrize("value", QUOTED_VALUES)
def test_a_quoted_value_reads_back_from_json_on_one_printable_line(value: str) -> None:
    line = log_line([(FIELD_KEY, value)])

    assert json.loads(line.removeprefix(line_of_value(""))) == value
    assert line.isprintable()
    assert line.splitlines() == [line]


def test_log_line_writes_an_empty_value_as_nothing() -> None:
    assert log_line([(FIELD_KEY, "")]) == line_of_value("")


def test_quoted_wraps_a_name_in_single_quotes() -> None:
    assert quoted("upper") == "'upper'"
