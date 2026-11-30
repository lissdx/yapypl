"""The consumer: the receiving end of the stream between two neighbouring stages."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from anyio.streams.memory import MemoryObjectReceiveStream

    from ._envelope import Envelope


class Consumer:
    """The end of a stream through which a stage takes the envelopes of the previous stage."""

    def __init__(self, receive: MemoryObjectReceiveStream[Envelope]) -> None:
        """Wrap the receiving end of a stream."""
        self._receive = receive

    def __aiter__(self) -> AsyncIterator[Envelope]:
        """Iterate over the envelopes until the previous stage closes its producer."""
        return self._receive

    def close(self) -> None:
        """Close the stream: a later send of the previous stage fails at once."""
        self._receive.close()
