"""Stub messages and stub handlers for every role: the only messages and handlers of the tests."""

import threading
from dataclasses import dataclass
from itertools import count
from typing import TYPE_CHECKING

from opentelemetry import trace

from yapypl._handler import (
    CollectorHandler,
    FeederHandler,
    HandlerMethod,
    Message,
    ProcessorHandler,
    SplitterHandler,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from opentelemetry.trace import SpanContext

# The longest time, in seconds, that a blocking stub waits for its release. A wait that no test
# releases ends with an exception after this time, so that no test run can hang.
RELEASE_WAIT_SECONDS = 5.0


@dataclass(frozen=True)
class StubMessage(Message):
    """The message of the tests: one text."""

    text: str


class ListFeeder(FeederHandler[StubMessage]):
    """A feeder that gives the messages it was created with, in their order."""

    def __init__(self, messages: Sequence[StubMessage], *, name: str, description: str) -> None:
        """Keep the messages to give."""
        super().__init__(name=name, description=description)
        self._messages = tuple(messages)

    def produce(self) -> Iterator[StubMessage]:
        """Return an iterator of the messages."""
        return iter(self._messages)


class UpperProcessor(ProcessorHandler[StubMessage, StubMessage]):
    """A processor that turns the text of a message into upper case."""

    def handle(self, message: StubMessage) -> StubMessage:
        """Return a message with the text in upper case."""
        return StubMessage(message.text.upper())


class WordSplitter(SplitterHandler[StubMessage, StubMessage]):
    """A splitter that splits the text of a message on whitespace."""

    def handle(self, message: StubMessage) -> list[StubMessage]:
        """Return one message for each word of the text, in order."""
        return [StubMessage(word) for word in message.text.split()]


class ListCollector(CollectorHandler[StubMessage, list[StubMessage]]):
    """A collector whose result is the list of its messages, in arrival order."""

    def __init__(self, *, name: str, description: str) -> None:
        """Start with no messages."""
        super().__init__(name=name, description=description)
        self._messages: list[StubMessage] = []

    def handle(self, message: StubMessage) -> None:
        """Keep the message."""
        self._messages.append(message)

    def finish(self) -> list[StubMessage]:
        """Return the messages in arrival order."""
        return list(self._messages)


class _RaisingCall:
    """Counts the calls of one method from 0 and raises an exception in the chosen call."""

    def __init__(self, index: int, error: Exception) -> None:
        """Keep the index of the call that raises, and the exception to raise."""
        self._index = index
        self._error = error
        self._calls = count()

    def enter(self) -> None:
        """Count one call, and raise the exception when it is the chosen call."""
        if next(self._calls) == self._index:
            raise self._error


class RaisingFeeder(ListFeeder):
    """A list feeder whose chosen step raises the given exception.

    The index counts the steps of the iterator from 0, as ``yapypl.call.index`` does. The step
    that finds the messages exhausted is a step too.
    """

    def __init__(
        self,
        messages: Sequence[StubMessage],
        raising_index: int,
        error: Exception,
        *,
        name: str,
        description: str,
    ) -> None:
        """Keep the messages to give, the index of the step that raises, and the exception."""
        super().__init__(messages, name=name, description=description)
        self._raising = _RaisingCall(raising_index, error)

    def produce(self) -> Iterator[StubMessage]:
        """Return an iterator of the messages whose chosen step raises."""
        for message in super().produce():
            self._raising.enter()
            yield message
        self._raising.enter()


class RaisingProcessor(UpperProcessor):
    """An upper-case processor whose chosen ``handle()`` call raises the given exception.

    The index counts the ``handle()`` calls from 0, as ``yapypl.call.index`` does.
    """

    def __init__(
        self, raising_index: int, error: Exception, *, name: str, description: str
    ) -> None:
        """Keep the index of the call that raises, and the exception."""
        super().__init__(name=name, description=description)
        self._raising = _RaisingCall(raising_index, error)

    def handle(self, message: StubMessage) -> StubMessage:
        """Raise in the chosen call; in every other call, do as the upper-case processor."""
        self._raising.enter()
        return super().handle(message)


class RaisingSplitter(WordSplitter):
    """A word splitter whose chosen ``handle()`` call raises the given exception.

    The index counts the ``handle()`` calls from 0, as ``yapypl.call.index`` does.
    """

    def __init__(
        self, raising_index: int, error: Exception, *, name: str, description: str
    ) -> None:
        """Keep the index of the call that raises, and the exception."""
        super().__init__(name=name, description=description)
        self._raising = _RaisingCall(raising_index, error)

    def handle(self, message: StubMessage) -> list[StubMessage]:
        """Raise in the chosen call; in every other call, do as the word splitter."""
        self._raising.enter()
        return super().handle(message)


class RaisingCollector(ListCollector):
    """A list collector whose chosen call of one method raises the given exception.

    The method is ``HandlerMethod.HANDLE`` or ``HandlerMethod.FINISH``. The index counts the
    calls of that method from 0, as ``yapypl.call.index`` does.
    """

    def __init__(
        self,
        raising_index: int,
        error: Exception,
        method: HandlerMethod,
        *,
        name: str,
        description: str,
    ) -> None:
        """Keep the index of the call that raises, the exception, and the method that raises."""
        super().__init__(name=name, description=description)
        self._raising = _RaisingCall(raising_index, error)
        self._raising_method = method

    def handle(self, message: StubMessage) -> None:
        """Raise in the chosen call; in every other call, do as the list collector."""
        self._enter(HandlerMethod.HANDLE)
        super().handle(message)

    def finish(self) -> list[StubMessage]:
        """Raise in the chosen call; in every other call, do as the list collector."""
        self._enter(HandlerMethod.FINISH)
        return super().finish()

    def _enter(self, method: HandlerMethod) -> None:
        """Count one call of a method, when it is the method that raises."""
        if method is self._raising_method:
            self._raising.enter()


class BlockingFeeder(ListFeeder):
    """A list feeder whose first step waits until a test releases it.

    The first step sets ``entered``, waits for ``release`` and then goes on as the list feeder.
    A wait that is not released within ``RELEASE_WAIT_SECONDS`` ends with a ``TimeoutError``.
    """

    def __init__(self, messages: Sequence[StubMessage], *, name: str, description: str) -> None:
        """Keep the messages to give, and create the two events."""
        super().__init__(messages, name=name, description=description)
        self.entered = threading.Event()
        self.release = threading.Event()

    def produce(self) -> Iterator[StubMessage]:
        """Return an iterator of the messages whose first step waits for the release."""
        self.entered.set()
        if not self.release.wait(RELEASE_WAIT_SECONDS):
            raise TimeoutError
        yield from super().produce()


class RecordingProcessor(UpperProcessor):
    """An upper-case processor that records where each ``handle()`` call runs.

    ``thread_idents`` gets the ident of the thread of each call, and ``span_contexts`` the context
    of the span that is current in the call, both in call order.
    """

    def __init__(self, *, name: str, description: str) -> None:
        """Start with no call."""
        super().__init__(name=name, description=description)
        self.thread_idents: list[int] = []
        self.span_contexts: list[SpanContext] = []

    def handle(self, message: StubMessage) -> StubMessage:
        """Record the thread and the current span; then do as the upper-case processor."""
        self.thread_idents.append(threading.get_ident())
        self.span_contexts.append(trace.get_current_span().get_span_context())
        return super().handle(message)


class RecordingCollector[ResultT](CollectorHandler[StubMessage, ResultT]):
    """Record collected messages, call order, worker threads and current spans for both methods."""

    def __init__(self, result: ResultT, *, name: str, description: str) -> None:
        """Keep the exact result to return from finish and start with no observations."""
        super().__init__(name=name, description=description)
        self._result = result
        self.messages: list[StubMessage] = []
        self.methods: list[HandlerMethod] = []
        self.thread_idents: list[int] = []
        self.span_contexts: list[SpanContext] = []

    def handle(self, message: StubMessage) -> None:
        """Record the handle call and retain its message."""
        self._record(HandlerMethod.HANDLE)
        self.messages.append(message)

    def finish(self) -> ResultT:
        """Record the finish call and return the exact given result, including None."""
        self._record(HandlerMethod.FINISH)
        return self._result

    def _record(self, method: HandlerMethod) -> None:
        """Keep this call's method, thread and current span in call order."""
        self.methods.append(method)
        self.thread_idents.append(threading.get_ident())
        self.span_contexts.append(trace.get_current_span().get_span_context())


class BlockingCollector(RecordingCollector[None]):
    """A recording collector whose handle calls wait until the test releases them."""

    def __init__(self, *, name: str, description: str) -> None:
        """Start with no calls and create the entry and release events."""
        super().__init__(None, name=name, description=description)
        self.entered = threading.Event()
        self.release = threading.Event()

    def handle(self, message: StubMessage) -> None:
        """Wait for the bounded release before recording the completed handle call."""
        self.entered.set()
        if not self.release.wait(RELEASE_WAIT_SECONDS):
            raise TimeoutError
        super().handle(message)


class RecordingParts(list[StubMessage]):
    """A sequence that records its iteration and can raise after yielding its first part."""

    def __init__(self, parts: Sequence[StubMessage], error: Exception | None = None) -> None:
        """Keep the parts and optional iteration failure; start with no observations."""
        super().__init__(parts)
        self._error = error
        self.thread_idents: list[int] = []
        self.span_contexts: list[SpanContext] = []

    def __iter__(self) -> Iterator[StubMessage]:
        """Record the thread and current span before yielding parts or raising."""
        self.thread_idents.append(threading.get_ident())
        self.span_contexts.append(trace.get_current_span().get_span_context())
        for part in super().__iter__():
            yield part
            if self._error is not None:
                raise self._error


class RecordingSplitter(SplitterHandler[StubMessage, StubMessage]):
    """A splitter that records each call and returns the given sequence without iterating it."""

    def __init__(self, parts: Sequence[StubMessage], *, name: str, description: str) -> None:
        """Keep the sequence to return and start with no call observations."""
        super().__init__(name=name, description=description)
        self._parts = parts
        self.thread_idents: list[int] = []
        self.span_contexts: list[SpanContext] = []

    def handle(self, message: StubMessage) -> Sequence[StubMessage]:
        """Record the thread and current span, then return the unmaterialized sequence."""
        self.thread_idents.append(threading.get_ident())
        self.span_contexts.append(trace.get_current_span().get_span_context())
        return self._parts


class BlockingProcessor(UpperProcessor):
    """An upper-case processor whose ``handle()`` calls wait until a test releases them.

    Each call sets ``entered`` and waits for ``release``. It then raises the exception that the
    processor was created with, or does as the upper-case processor when there is none.
    ``release`` stays set after the first release, so every later call goes straight on. A wait
    that is not released within ``RELEASE_WAIT_SECONDS`` ends with a ``TimeoutError``.
    """

    def __init__(self, error: Exception | None = None, *, name: str, description: str) -> None:
        """Keep the exception to raise after the release, if any, and create the two events."""
        super().__init__(name=name, description=description)
        self._error = error
        self.entered = threading.Event()
        self.release = threading.Event()

    def handle(self, message: StubMessage) -> StubMessage:
        """Wait for the release; then raise the exception, or do as the upper-case processor."""
        self.entered.set()
        if not self.release.wait(RELEASE_WAIT_SECONDS):
            raise TimeoutError
        if self._error is not None:
            raise self._error
        return super().handle(message)


class RecordingFeeder(ListFeeder):
    """Record the thread and current span separately for produce and every iterator step."""

    def __init__(self, messages: Sequence[StubMessage], *, name: str, description: str) -> None:
        """Keep the messages and start with no observations."""
        super().__init__(messages, name=name, description=description)
        self.produce_thread_idents: list[int] = []
        self.produce_span_contexts: list[SpanContext] = []
        self.step_thread_idents: list[int] = []
        self.step_span_contexts: list[SpanContext] = []

    def produce(self) -> Iterator[StubMessage]:
        """Record the non-generator call and return an iterator that records each step."""
        self.produce_thread_idents.append(threading.get_ident())
        self.produce_span_contexts.append(trace.get_current_span().get_span_context())
        return self._steps(super().produce())

    def _steps(self, messages: Iterator[StubMessage]) -> Iterator[StubMessage]:
        """Record every advancement, including the step that exhausts the iterator."""
        while True:
            self.step_thread_idents.append(threading.get_ident())
            self.step_span_contexts.append(trace.get_current_span().get_span_context())
            try:
                message = next(messages)
            except StopIteration:
                return
            yield message


class RaisingProduceFeeder(FeederHandler[StubMessage]):
    """A feeder whose non-generator produce call raises before returning an iterator."""

    def __init__(self, error: Exception, *, name: str, description: str) -> None:
        """Keep the exception that produce raises."""
        super().__init__(name=name, description=description)
        self._error = error

    def produce(self) -> Iterator[StubMessage]:
        """Raise directly, without returning an iterator."""
        raise self._error
