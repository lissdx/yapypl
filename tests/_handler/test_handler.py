"""Tests of the handler contracts: the roles and methods, the four bases and the stubs."""

import dataclasses
import inspect
from functools import partial
from typing import TYPE_CHECKING

import pytest

from yapypl._handler import (
    CollectorHandler,
    FeederHandler,
    HandlerMethod,
    HandlerRole,
    Message,
    ProcessorHandler,
    SplitterHandler,
)

from ..stubs import (
    BlockingFeeder,
    BlockingProcessor,
    ListCollector,
    ListFeeder,
    RaisingCollector,
    RaisingFeeder,
    RaisingProcessor,
    RaisingProduceFeeder,
    RaisingSplitter,
    RecordingFeeder,
    RecordingProcessor,
    StubMessage,
    UpperProcessor,
    WordSplitter,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from yapypl._handler import Handler

NAME = "stub"
DESCRIPTION = "a handler of the tests"

TEXT = "some text"
OTHER_TEXT = "another text"

MESSAGES = [StubMessage("first"), StubMessage("second"), StubMessage("third")]

# The arguments of a raising stub: the index of the call that raises, and the exception.
RAISING_INDEX = 1
ERROR = RuntimeError()

# What a step of an iterator gives when the iterator has no more items.
END = object()

# The role that each base class gives its handlers.
ROLES: dict[type[Handler], HandlerRole] = {
    FeederHandler: HandlerRole.FEEDER,
    ProcessorHandler: HandlerRole.PROCESSOR,
    SplitterHandler: HandlerRole.SPLITTER,
    CollectorHandler: HandlerRole.COLLECTOR,
}

# The abstract methods of each base class.
ABSTRACT_METHODS: dict[type[Handler], list[HandlerMethod]] = {
    FeederHandler: [HandlerMethod.PRODUCE],
    ProcessorHandler: [HandlerMethod.HANDLE],
    SplitterHandler: [HandlerMethod.HANDLE],
    CollectorHandler: [HandlerMethod.HANDLE, HandlerMethod.FINISH],
}

# Every stub handler: its base class, and how a test creates it from a name and a description.
# A creator is typed loosely, so that a test can call it with arguments that Python must reject.
STUBS: list[tuple[type[Handler], Callable[..., Handler]]] = [
    (FeederHandler, partial(ListFeeder, MESSAGES)),
    (ProcessorHandler, UpperProcessor),
    (SplitterHandler, WordSplitter),
    (CollectorHandler, ListCollector),
    (FeederHandler, partial(RaisingFeeder, MESSAGES, RAISING_INDEX, ERROR)),
    (ProcessorHandler, partial(RaisingProcessor, RAISING_INDEX, ERROR)),
    (SplitterHandler, partial(RaisingSplitter, RAISING_INDEX, ERROR)),
    (CollectorHandler, partial(RaisingCollector, RAISING_INDEX, ERROR, HandlerMethod.HANDLE)),
    (FeederHandler, partial(BlockingFeeder, MESSAGES)),
    (ProcessorHandler, RecordingProcessor),
    (ProcessorHandler, BlockingProcessor),
    (FeederHandler, partial(RecordingFeeder, MESSAGES)),
    (FeederHandler, partial(RaisingProduceFeeder, ERROR)),
]

CREATORS = [create for _, create in STUBS]


def test_handler_role_holds_exactly_the_four_roles_in_order() -> None:
    assert list(HandlerRole) == [
        HandlerRole.FEEDER,
        HandlerRole.PROCESSOR,
        HandlerRole.SPLITTER,
        HandlerRole.COLLECTOR,
    ]


def test_handler_method_holds_exactly_the_three_methods_in_order() -> None:
    assert list(HandlerMethod) == [
        HandlerMethod.PRODUCE,
        HandlerMethod.HANDLE,
        HandlerMethod.FINISH,
    ]


@pytest.mark.parametrize("member", [*HandlerRole, *HandlerMethod])
def test_the_value_of_a_role_or_a_method_is_its_name_in_lower_case(
    member: HandlerRole | HandlerMethod,
) -> None:
    assert member.value == member.name.lower()


@pytest.mark.parametrize(("base", "create"), STUBS)
def test_a_handler_has_the_role_of_its_base_class(
    base: type[Handler], create: Callable[..., Handler]
) -> None:
    handler = create(name=NAME, description=DESCRIPTION)

    assert isinstance(handler, base)
    assert handler.role == ROLES[base]


@pytest.mark.parametrize("create", CREATORS)
def test_the_three_fields_of_a_handler_are_strings(create: Callable[..., Handler]) -> None:
    handler = create(name=NAME, description=DESCRIPTION)
    fields: list[object] = [handler.role, handler.name, handler.description]

    assert all(isinstance(field, str) for field in fields)


@pytest.mark.parametrize("create", CREATORS)
def test_the_name_and_the_description_of_a_handler_are_read_back(
    create: Callable[..., Handler],
) -> None:
    handler = create(name=NAME, description=DESCRIPTION)

    assert handler.name == NAME
    assert handler.description == DESCRIPTION


@pytest.mark.parametrize("create", CREATORS)
def test_a_handler_cannot_be_created_without_a_name(create: Callable[..., Handler]) -> None:
    with pytest.raises(TypeError):
        create(description=DESCRIPTION)


@pytest.mark.parametrize("create", CREATORS)
def test_a_handler_cannot_be_created_without_a_description(
    create: Callable[..., Handler],
) -> None:
    with pytest.raises(TypeError):
        create(name=NAME)


@pytest.mark.parametrize("create", CREATORS)
def test_a_handler_takes_its_name_and_description_by_keyword_only(
    create: Callable[..., Handler],
) -> None:
    with pytest.raises(TypeError):
        create(NAME, DESCRIPTION)


@pytest.mark.parametrize(("base", "create"), STUBS)
def test_a_handler_cannot_be_given_a_role(
    base: type[Handler], create: Callable[..., Handler]
) -> None:
    with pytest.raises(TypeError):
        create(name=NAME, description=DESCRIPTION, role=ROLES[base])


@pytest.mark.parametrize("base", list(ROLES))
def test_a_base_class_cannot_be_created_directly(base: Callable[..., Handler]) -> None:
    with pytest.raises(TypeError):
        base(name=NAME, description=DESCRIPTION)


@pytest.mark.parametrize(("base", "methods"), ABSTRACT_METHODS.items())
def test_a_base_class_is_abstract_in_exactly_its_methods(
    base: type[Handler], methods: list[HandlerMethod]
) -> None:
    assert base.__abstractmethods__ == frozenset(methods)


@pytest.mark.parametrize(
    ("base", "method"),
    [(base, method) for base, methods in ABSTRACT_METHODS.items() for method in methods],
)
def test_an_abstract_method_is_a_plain_function_and_not_a_coroutine_function(
    base: type[Handler], method: HandlerMethod
) -> None:
    function = getattr(base, method)

    assert inspect.isfunction(function)
    assert not inspect.iscoroutinefunction(function)


@pytest.mark.parametrize("message", MESSAGES)
def test_a_stub_message_is_a_message(message: object) -> None:
    assert isinstance(message, Message)


@pytest.mark.parametrize("field_name", [field.name for field in dataclasses.fields(StubMessage)])
def test_a_stub_message_cannot_be_changed_after_creation(field_name: str) -> None:
    message = StubMessage(TEXT)

    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(message, field_name, OTHER_TEXT)


def test_a_list_feeder_gives_its_messages_in_order_one_for_each_step() -> None:
    feeder = ListFeeder(MESSAGES, name=NAME, description=DESCRIPTION)

    iterator = feeder.produce()
    steps = [next(iterator, END) for _ in range(len(MESSAGES) + 1)]

    assert iter(iterator) is iterator
    assert steps == [*MESSAGES, END]


def test_a_list_feeder_without_messages_gives_nothing() -> None:
    feeder = ListFeeder([], name=NAME, description=DESCRIPTION)

    assert next(feeder.produce(), END) is END


def test_an_upper_processor_returns_one_message_with_the_text_in_upper_case() -> None:
    processor = UpperProcessor(name=NAME, description=DESCRIPTION)

    assert processor.handle(StubMessage("hello")) == StubMessage("HELLO")


def test_a_word_splitter_returns_one_message_for_each_word_in_order() -> None:
    splitter = WordSplitter(name=NAME, description=DESCRIPTION)

    assert splitter.handle(StubMessage("two words")) == [StubMessage("two"), StubMessage("words")]


def test_a_word_splitter_returns_no_message_for_an_empty_text() -> None:
    splitter = WordSplitter(name=NAME, description=DESCRIPTION)

    assert splitter.handle(StubMessage("")) == []


def test_a_list_collector_returns_its_messages_in_arrival_order() -> None:
    collector = ListCollector(name=NAME, description=DESCRIPTION)
    first, second = StubMessage("a"), StubMessage("b")

    returned = [collector.handle(first), collector.handle(second)]

    assert returned == [None, None]
    assert collector.finish() == [first, second]


def test_a_list_collector_without_messages_returns_an_empty_list() -> None:
    collector = ListCollector(name=NAME, description=DESCRIPTION)

    assert collector.finish() == []
