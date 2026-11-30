"""Tests of the envelope and of the producer and consumer ends of a stream."""

import dataclasses
from typing import TYPE_CHECKING

import anyio
import pytest

from yapypl._stage._consumer import Consumer
from yapypl._stage._envelope import Envelope
from yapypl._stage._producer import Producer

from ..stubs import StubMessage

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

# What the pair fixture gives: a producer and a consumer over the two ends of one stream.
type Pair = tuple[Producer, Consumer]

# The buffer size of the streams of the tests: none, as between the stages of a pipeline.
BUFFER_SIZE = 0

MESSAGE = StubMessage("a message")
OTHER_MESSAGE = StubMessage("another message")
MESSAGE_INDEX = 3

# A carrier as the feeder stage attaches it to an envelope. The envelope neither reads nor
# changes it.
CARRIER = {"test.carrier": "a trace context"}

ENVELOPE = Envelope(message=MESSAGE, carrier=CARRIER, message_index=MESSAGE_INDEX)

# Three envelopes to send in this order.
ENVELOPES = tuple(
    Envelope(message=StubMessage(text), carrier=CARRIER, message_index=index)
    for index, text in enumerate(("first", "second", "third"))
)


class Send:
    """One send of an envelope, run as a task: whether it returned, and what it raised."""

    def __init__(self, producer: Producer, envelope: Envelope) -> None:
        """Keep the producer and the envelope; the send has neither returned nor raised yet."""
        self._producer = producer
        self._envelope = envelope
        self.returned = False
        self.error: Exception | None = None

    async def run(self) -> None:
        """Send the envelope; record that the send returned, or the exception it raised."""
        try:
            await self._producer.send(self._envelope)
        except Exception as error:
            self.error = error
        else:
            self.returned = True


async def send_then_close(producer: Producer, envelopes: Iterable[Envelope]) -> None:
    """Send the envelopes in order, then close the producer."""
    for envelope in envelopes:
        await producer.send(envelope)
    producer.close()


@pytest.fixture
def pair() -> Iterator[Pair]:
    """Yield a producer and a consumer over the two ends of one stream; close both ends after."""
    send, receive = anyio.create_memory_object_stream[Envelope](BUFFER_SIZE)
    with send, receive:
        yield Producer(send), Consumer(receive)


@pytest.mark.anyio
async def test_a_send_waits_until_the_consumer_takes_the_envelope(pair: Pair) -> None:
    producer, consumer = pair
    send = Send(producer, ENVELOPE)

    # A failed assertion inside the task group cancels a waiting send, so the test cannot hang.
    async with anyio.create_task_group() as tasks:
        tasks.start_soon(send.run)
        await anyio.wait_all_tasks_blocked()
        assert not send.returned
        assert send.error is None

        taken = await anext(aiter(consumer))
        await anyio.wait_all_tasks_blocked()
        assert taken is ENVELOPE
        assert send.returned
        assert send.error is None


@pytest.mark.anyio
async def test_the_consumer_gives_the_envelopes_in_send_order_and_ends_when_the_producer_closes(
    pair: Pair,
) -> None:
    producer, consumer = pair
    received: list[Envelope] = []

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(send_then_close, producer, ENVELOPES)
        async for envelope in consumer:
            received.append(envelope)

    assert len(received) == len(ENVELOPES)
    assert all(got is sent for got, sent in zip(received, ENVELOPES, strict=True))


@pytest.mark.anyio
async def test_closing_the_producer_without_a_send_ends_the_consumer_loop(pair: Pair) -> None:
    producer, consumer = pair

    producer.close()
    received = [envelope async for envelope in consumer]

    assert received == []


@pytest.mark.anyio
async def test_a_send_after_the_consumer_closes_fails_at_once_with_the_anyio_error(
    pair: Pair,
) -> None:
    producer, consumer = pair
    send = Send(producer, ENVELOPE)

    consumer.close()
    # A failed assertion inside the task group cancels a waiting send, so the test cannot hang.
    async with anyio.create_task_group() as tasks:
        tasks.start_soon(send.run)
        await anyio.wait_all_tasks_blocked()
        assert not send.returned
        assert type(send.error) is anyio.BrokenResourceError


def test_with_message_gives_a_new_envelope_with_the_same_carrier_and_message_index() -> None:
    envelope = Envelope(message=MESSAGE, carrier=CARRIER, message_index=MESSAGE_INDEX)

    moved = envelope.with_message(OTHER_MESSAGE)

    assert moved is not envelope
    assert moved.message is OTHER_MESSAGE
    assert moved.carrier is CARRIER
    assert moved.message_index == MESSAGE_INDEX
    assert envelope.message is MESSAGE


@pytest.mark.parametrize("name", [field.name for field in dataclasses.fields(Envelope)])
def test_an_envelope_is_frozen(name: str) -> None:
    envelope = Envelope(message=MESSAGE, carrier=CARRIER, message_index=MESSAGE_INDEX)

    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(envelope, name, OTHER_MESSAGE)

    assert envelope.message is MESSAGE
    assert envelope.carrier is CARRIER
    assert envelope.message_index == MESSAGE_INDEX
