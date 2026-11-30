"""Message, HandlerRole, HandlerMethod, Handler and the four handler base classes."""

from abc import ABC, abstractmethod
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence


class Message:
    """Base class of application messages. The library reads none of its attributes."""


class HandlerRole(StrEnum):
    """The roles of a handler. A member's value is the text of its role."""

    FEEDER = "feeder"
    PROCESSOR = "processor"
    SPLITTER = "splitter"
    COLLECTOR = "collector"


class HandlerMethod(StrEnum):
    """The handler methods that the library calls. A member's value is the name of its method."""

    PRODUCE = "produce"
    HANDLE = "handle"
    FINISH = "finish"


class Handler(ABC):
    """Base of the four handler base classes: the role, the name and the description.

    An application subclasses one of the four base classes, which sets the role. The methods
    of a handler are synchronous code.
    """

    _role: ClassVar[HandlerRole]

    def __init__(self, *, name: str, description: str) -> None:
        """Create a handler with its name and its short description."""
        self._name = name
        self._description = description

    @property
    def role(self) -> str:
        """The role of the handler, which its base class sets."""
        return self._role

    @property
    def name(self) -> str:
        """The name of the handler, which the application gives."""
        return self._name

    @property
    def description(self) -> str:
        """The short description of the handler, which the application gives."""
        return self._description


class FeederHandler[OutT: Message](Handler):
    """Base class of a feeder, the handler that produces the messages of a run.

    A subclass with its own ``__init__`` calls ``super().__init__(name=..., description=...)``.
    """

    _role = HandlerRole.FEEDER

    @abstractmethod
    def produce(self) -> Iterator[OutT]:
        """Return an iterator of the feeder's messages, which the library takes one at a time."""


class ProcessorHandler[InT: Message, OutT: Message](Handler):
    """Base class of a processor, the handler that turns one message into one message.

    A subclass with its own ``__init__`` calls ``super().__init__(name=..., description=...)``.
    """

    _role = HandlerRole.PROCESSOR

    @abstractmethod
    def handle(self, message: InT) -> OutT:
        """Handle one message and return exactly one message."""


class SplitterHandler[InT: Message, OutT: Message](Handler):
    """Base class of a splitter, the handler that turns one message into zero or more messages.

    A subclass with its own ``__init__`` calls ``super().__init__(name=..., description=...)``.
    """

    _role = HandlerRole.SPLITTER

    @abstractmethod
    def handle(self, message: InT) -> Sequence[OutT]:
        """Handle one message and return a sequence of messages; an empty one drops the input."""


class CollectorHandler[InT: Message, ResultT](Handler):
    """Base class of a collector, the handler that takes the messages and returns the result.

    A subclass with its own ``__init__`` calls ``super().__init__(name=..., description=...)``.
    """

    _role = HandlerRole.COLLECTOR

    @abstractmethod
    def handle(self, message: InT) -> None:
        """Handle one message and return nothing."""

    @abstractmethod
    def finish(self) -> ResultT:
        """Return the result of the run.

        The library calls ``finish()`` once when the input has ended, also when there was no
        message. It does not call it when the run has failed or was cancelled.
        """
