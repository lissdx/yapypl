"""The producer: the sending end of the stream between two neighbouring stages."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from anyio.streams.memory import MemoryObjectSendStream

    from ._envelope import Envelope


class Producer:
    """The end of a stream through which a stage sends its envelopes to the next stage."""

    def __init__(self, send: MemoryObjectSendStream[Envelope]) -> None:
        """Wrap the sending end of a stream that has no buffer."""
        self._send = send

    async def send(self, envelope: Envelope) -> None:
        """Send an envelope and wait until the next stage takes it.

        AnyIO's exceptions propagate unchanged, for example ``BrokenResourceError`` when the next
        stage has closed its consumer.
        """
        await self._send.send(envelope)

    def close(self) -> None:
        """Close the stream: the next stage's consumer ends after the envelopes already sent."""
        self._send.close()
