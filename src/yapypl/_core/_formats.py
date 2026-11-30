"""The library name, the message kinds, and the common and four specific message formats."""

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

LIBRARY_NAME = "yapypl"

# The separators of a log line. Each is also a reason to quote a value that holds it.
_FIELD_SEPARATOR = " "
_KEY_VALUE_SEPARATOR = "="

# The quote around a log line value that needs quotes, and the character that starts an escape.
_VALUE_QUOTE = '"'
_ESCAPE = "\\"

# A value that holds one of these characters, or a non-printable one, is written in quotes.
_QUOTING_CHARACTERS = frozenset({_FIELD_SEPARATOR, _KEY_VALUE_SEPARATOR, _VALUE_QUOTE, _ESCAPE})

# The characters with a short escape, each with the text that follows the escape character.
_SHORT_ESCAPES = {
    _VALUE_QUOTE: _VALUE_QUOTE,
    _ESCAPE: _ESCAPE,
    "\n": "n",
    "\r": "r",
    "\t": "t",
}

# Every other non-printable character gets one escape for each of its UTF-16 code units.
# The encoding is big-endian, the byte order that ``int.from_bytes`` reads by default.
_CODE_UNIT_ENCODING = "utf-16-be"
_CODE_UNIT_BYTES = 2
_KEEP_LONE_SURROGATES = "surrogatepass"


class MessageKind(StrEnum):
    """The kinds of message the library produces. A member's value is the label of its kind."""

    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"
    OUTPUT = "OUTPUT"


def format_message(kind: MessageKind, body: str) -> str:
    """Return a message in the common format, which every message of the library shares."""
    return f"[{LIBRARY_NAME}] {kind.value} {body}"


def error_message(text: str) -> str:
    """Return an error message: the common format with the kind ``ERROR``."""
    return format_message(MessageKind.ERROR, text)


def warning_message(text: str) -> str:
    """Return a warning: the common format with the kind ``WARNING``."""
    return format_message(MessageKind.WARNING, text)


def log_line(fields: Iterable[tuple[str, object]]) -> str:
    """Return an info or log line: the common format with the kind ``INFO``.

    The body holds the fields as ``key=value``, joined with single spaces. A key is written as
    given. A value is written as its text, ``str(value)``; a text that holds a separator, a
    double quote, a backslash or a non-printable character is written as a JSON string of
    printable characters. A log line is therefore always one line.
    """
    body = _FIELD_SEPARATOR.join(
        f"{key}{_KEY_VALUE_SEPARATOR}{_written(value)}" for key, value in fields
    )
    return format_message(MessageKind.INFO, body)


def output_message(text: str) -> str:
    """Return a line of printed output: the common format with the kind ``OUTPUT``."""
    return format_message(MessageKind.OUTPUT, text)


def quoted(name: str) -> str:
    """Return a name in single quotes, as the body of a message writes it."""
    return f"'{name}'"


def _written(value: object) -> str:
    """Return a value as a log line writes it: its text, in quotes when the text needs them."""
    text = str(value)
    if text.isprintable() and _QUOTING_CHARACTERS.isdisjoint(text):
        return text
    return _VALUE_QUOTE + "".join(_escaped(text)) + _VALUE_QUOTE


def _escaped(text: str) -> Iterator[str]:
    """Yield the pieces of a text as a JSON string writes them between its quotes."""
    for character in text:
        if character in _SHORT_ESCAPES:
            yield _ESCAPE + _SHORT_ESCAPES[character]
        elif character.isprintable():
            yield character
        else:
            yield from _code_unit_escapes(character)


def _code_unit_escapes(character: str) -> Iterator[str]:
    """Yield the JSON Unicode escape of each UTF-16 code unit of a character."""
    encoded = character.encode(_CODE_UNIT_ENCODING, _KEEP_LONE_SURROGATES)
    for start in range(0, len(encoded), _CODE_UNIT_BYTES):
        unit = int.from_bytes(encoded[start : start + _CODE_UNIT_BYTES])
        yield f"{_ESCAPE}u{unit:04x}"
