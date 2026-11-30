"""The envelope: a message with the trace context and message index that travel next to it."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .._handler import Message


@dataclass(frozen=True, slots=True)
class Envelope:
    """A message between two stages, with the context of the outer span it belongs to.

    ``carrier`` holds the W3C Trace Context of the outer span, and ``message_index`` the index of
    the outer span's feeder message. The envelope itself neither reads nor changes the message
    or the carrier; it passes both on as they were given.
    """

    message: Message
    carrier: Mapping[str, str]
    message_index: int

    def with_message(self, message: Message) -> Envelope:
        """Return a new envelope with the given message and the same carrier and message index."""
        return replace(self, message=message)
