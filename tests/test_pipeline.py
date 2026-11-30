"""Tests of the pipeline: the build rules, the run, handler failures and cancellation."""

import asyncio
import inspect
import threading
from itertools import pairwise
from typing import TYPE_CHECKING, Any, assert_type

import anyio
import pytest
from opentelemetry.trace import StatusCode

import yapypl
from yapypl import Pipeline, PipelineBuildError, PipelineRunError, _errors, _handler, _pipeline
from yapypl._core import error_message, quoted
from yapypl._handler import HandlerMethod, HandlerRole
from yapypl._pipeline import BuildErrorText
from yapypl._stage import Producer, RunControl, StageFailure
from yapypl._tracing import SpanAttribute

from ._stage.harness import (
    DEADLINE_SECONDS,
    PIPELINE_NAME,
    attribute,
    call_spans_of,
    entered,
    outer_spans_of,
    records_exception,
    until,
)
from .stubs import (
    BlockingCollector,
    BlockingFeeder,
    BlockingProcessor,
    ListCollector,
    ListFeeder,
    RaisingCollector,
    RaisingFeeder,
    RaisingProcessor,
    RaisingProduceFeeder,
    RaisingSplitter,
    RecordingCollector,
    RecordingFeeder,
    RecordingProcessor,
    RecordingSplitter,
    StubMessage,
    UpperProcessor,
    WordSplitter,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from opentelemetry.sdk.trace import ReadableSpan
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from opentelemetry.trace import TracerProvider

    from yapypl._handler import CollectorHandler, FeederHandler, ProcessorHandler, SplitterHandler
    from yapypl._stage import Envelope

    from .conftest import ProviderAndExporter

FEEDER_NAME = "questions"
PROCESSOR_NAME = "upper"
SPLITTER_NAME = "words"
COLLECTOR_NAME = "collect"

# The handler name of the stub of each role. No name is the text of a role, so that a message
# with a role in the place of a name cannot pass.
NAMES = {
    HandlerRole.FEEDER: FEEDER_NAME,
    HandlerRole.PROCESSOR: PROCESSOR_NAME,
    HandlerRole.SPLITTER: SPLITTER_NAME,
    HandlerRole.COLLECTOR: COLLECTOR_NAME,
}
DESCRIPTION = "a handler of the tests"

# The name of a handler that a pipeline rejects.
REJECTED_NAME = "rejected"

EMPTY = ""

# One space: not empty, because nothing is trimmed.
BLANK = " "

# The input texts and their messages; then what the stubs make of the texts: the word splitter
# the words, the upper-case processor the upper case.
TEXTS = ("red blue", "green", "gold white black")
MESSAGES = tuple(StubMessage(text) for text in TEXTS)
WORDS = tuple(word for text in TEXTS for word in text.split())
UPPER_TEXTS = tuple(text.upper() for text in TEXTS)
UPPER_WORDS = tuple(word.upper() for word in WORDS)

# The parts that a recording splitter returns for every message.
PARTS = (StubMessage("left"), StubMessage("right"))

# The roles of the stages after the feeder.
LATER_ROLES = [HandlerRole.PROCESSOR, HandlerRole.SPLITTER, HandlerRole.COLLECTOR]

# The stages of the smallest pipeline and of the four-stage pipeline of the tests, in stage order.
SMALLEST = (HandlerRole.FEEDER, HandlerRole.COLLECTOR)
FOUR_STAGES = (
    HandlerRole.FEEDER,
    HandlerRole.SPLITTER,
    HandlerRole.PROCESSOR,
    HandlerRole.COLLECTOR,
)

# What a started pipeline rejects: each add method, given by the role of its handler, and run(),
# given by None.
STARTED_CALLS: list[HandlerRole | None] = [*HandlerRole, None]

# The exception texts of failing handler calls, and the indexes of the first two calls of a method.
ERROR_TEXT = "the handler failed"
OTHER_ERROR_TEXT = "another handler failed"
FIRST_CALL = 0
SECOND_CALL = 1

# The stage index of the feeder of every pipeline: the first stage.
FEEDER_INDEX = 0

# The steps that a feeder takes while the next stage is busy with its first message: the step of
# that message, and one more, whose message waits in the feeder's send.
STEPS_WHILE_BLOCKED = 2

# The role and the handler name that fill the templates in the test of the build-error texts.
TEXT_ROLE = HandlerRole.SPLITTER
TEXT_NAME = SPLITTER_NAME

# The nine build-error texts, for the pipeline of the tests and the role and the handler above.
# This file is the test of their owner, so the words of the templates are written out. The error
# format, the quotes and the names come from their owners.
BUILD_ERROR_TEXTS = {
    BuildErrorText.EMPTY_PIPELINE_NAME: error_message("the pipeline name is empty"),
    BuildErrorText.ALREADY_STARTED: error_message(
        f"pipeline {quoted(PIPELINE_NAME)}: a pipeline runs once; build a new one"
    ),
    BuildErrorText.FEEDER_NOT_FIRST: error_message(
        f"pipeline {quoted(PIPELINE_NAME)}: the feeder must be the first stage"
    ),
    BuildErrorText.NO_FEEDER: error_message(
        f"pipeline {quoted(PIPELINE_NAME)}: add a feeder before {TEXT_ROLE} {quoted(TEXT_NAME)}"
    ),
    BuildErrorText.AFTER_COLLECTOR: error_message(
        f"pipeline {quoted(PIPELINE_NAME)}: the collector must be the last stage;"
        f" cannot add {TEXT_ROLE} {quoted(TEXT_NAME)}"
    ),
    BuildErrorText.EMPTY_HANDLER_NAME: error_message(
        f"pipeline {quoted(PIPELINE_NAME)}: a {TEXT_ROLE} has an empty name"
    ),
    BuildErrorText.EMPTY_DESCRIPTION: error_message(
        f"pipeline {quoted(PIPELINE_NAME)}: {TEXT_ROLE} {quoted(TEXT_NAME)}"
        " has an empty description"
    ),
    BuildErrorText.DUPLICATE_HANDLER_NAME: error_message(
        f"pipeline {quoted(PIPELINE_NAME)}: the handler name {quoted(TEXT_NAME)} is already used"
    ),
    BuildErrorText.INCOMPLETE: error_message(
        f"pipeline {quoted(PIPELINE_NAME)}: cannot run without a feeder and a collector"
    ),
}

# The eight names that the library publishes so far, each as the object of its private module.
PUBLISHED: list[type[object]] = [
    _pipeline.Pipeline,
    _handler.Message,
    _handler.FeederHandler,
    _handler.ProcessorHandler,
    _handler.SplitterHandler,
    _handler.CollectorHandler,
    _errors.PipelineBuildError,
    _errors.PipelineRunError,
]


class PipelineRun[ResultT]:
    """One run of a pipeline, awaited in a cancel scope of its own: how the run ended.

    A test awaits ``run``, or starts it as a task. Cancelling ``scope`` cancels the task that
    awaits the run of the pipeline, and not the test. ``results`` holds the result of a run that
    returned, ``error`` the exception of a run that raised one.
    """

    def __init__(self, pipeline: Pipeline[ResultT]) -> None:
        """Keep the pipeline; the run has not ended yet."""
        self._pipeline = pipeline
        self.scope = anyio.CancelScope()
        self.ended = False
        self.cancelled = False
        self.error: Exception | None = None
        self.results: list[ResultT] = []

    async def run(self) -> None:
        """Run the pipeline in the scope; record its result, its error or its cancellation."""
        with self.scope:
            try:
                self.results.append(await self._pipeline.run())
            except anyio.get_cancelled_exc_class():
                self.cancelled = True
                raise
            except Exception as error:
                self.error = error
            finally:
                self.ended = True


def build_message(text: BuildErrorText, **parts: str) -> str:
    """Return the message of a build error of the pipeline of the tests, built by the owners.

    The template is the text itself; the error format and the quotes come from ``_core``.
    ``parts`` gives what a template takes about a handler: ``role``, and ``h`` as a quoted name.
    """
    return error_message(text.format(p=quoted(PIPELINE_NAME), **parts))


def add_feeder(pipeline: Pipeline[Any], name: str, description: str) -> Pipeline[Any]:
    """Add a list feeder that gives MESSAGES; return what the add method returned."""
    return pipeline.add_feeder(ListFeeder(MESSAGES, name=name, description=description))


def add_processor(pipeline: Pipeline[Any], name: str, description: str) -> Pipeline[Any]:
    """Add an upper-case processor; return what the add method returned."""
    return pipeline.add_processor(UpperProcessor(name=name, description=description))


def add_splitter(pipeline: Pipeline[Any], name: str, description: str) -> Pipeline[Any]:
    """Add a word splitter; return what the add method returned."""
    return pipeline.add_splitter(WordSplitter(name=name, description=description))


def add_collector(pipeline: Pipeline[Any], name: str, description: str) -> Pipeline[Any]:
    """Add a list collector; return what the add method returned."""
    return pipeline.add_collector(ListCollector(name=name, description=description))


# How a test adds a stub handler of each role, with a name and a description, through the add
# method of the role.
ADD: dict[HandlerRole, Callable[[Pipeline[Any], str, str], Pipeline[Any]]] = {
    HandlerRole.FEEDER: add_feeder,
    HandlerRole.PROCESSOR: add_processor,
    HandlerRole.SPLITTER: add_splitter,
    HandlerRole.COLLECTOR: add_collector,
}


def add_stubs(pipeline: Pipeline[Any], *roles: HandlerRole) -> Pipeline[Any]:
    """Add the stub handler of each role, named as NAMES names its role; return the pipeline."""
    for role in roles:
        ADD[role](pipeline, NAMES[role], DESCRIPTION)
    return pipeline


def pipeline_with(provider: TracerProvider | None, *roles: HandlerRole) -> Pipeline[Any]:
    """Return a pipeline of the tests with the stub handlers of the roles, in this order."""
    return add_stubs(Pipeline(PIPELINE_NAME, tracer_provider=provider), *roles)


def stage_names(*roles: HandlerRole) -> dict[int, str]:
    """Return the handler name at each stage index of ``pipeline_with`` these roles."""
    return dict(enumerate(NAMES[role] for role in roles))


def stage_names_in(spans: Iterable[ReadableSpan]) -> dict[object, object]:
    """Return the handler name at each stage index, read from the call spans among the spans."""
    return {
        attribute(span, SpanAttribute.STAGE_INDEX): attribute(span, SpanAttribute.HANDLER_NAME)
        for span in call_spans_of(spans)
    }


async def stages_of_run(
    pipeline: Pipeline[Any], exporter: InMemorySpanExporter
) -> dict[object, object]:
    """Run a pipeline to its end; return the handler name at each stage index of the run.

    Every stage of a pipeline over MESSAGES makes a call, so the call spans name every stage.
    A test compares the result with ``stage_names``: it shows which handlers the pipeline holds
    and in which order. After a rejected call it shows that the call left the pipeline as it was.
    """
    with anyio.fail_after(DEADLINE_SECONDS):
        await pipeline.run()
    return stage_names_in(exporter.get_finished_spans())


async def call_again(pipeline: Pipeline[Any], call: HandlerRole | None) -> None:
    """Make one of STARTED_CALLS: add a new stub handler of a role, or run the pipeline."""
    if call is None:
        await pipeline.run()
    else:
        ADD[call](pipeline, REJECTED_NAME, DESCRIPTION)


def four_stages(
    provider: TracerProvider | None,
    *,
    feeder: FeederHandler[Any] | None = None,
    splitter: SplitterHandler[Any, Any] | None = None,
    processor: ProcessorHandler[Any, Any] | None = None,
    collector: CollectorHandler[Any, Any] | None = None,
) -> Pipeline[Any]:
    """Return a pipeline of the stages of FOUR_STAGES: feeder, splitter, processor, collector.

    A stage takes the given handler. Without one it takes the stub of its role that never fails,
    over MESSAGES. Every handler has the name of its role in NAMES, a given one too.
    """
    return (
        Pipeline(PIPELINE_NAME, tracer_provider=provider)
        .add_feeder(feeder or ListFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION))
        .add_splitter(splitter or WordSplitter(name=SPLITTER_NAME, description=DESCRIPTION))
        .add_processor(processor or UpperProcessor(name=PROCESSOR_NAME, description=DESCRIPTION))
        .add_collector(collector or ListCollector(name=COLLECTOR_NAME, description=DESCRIPTION))
    )


def failing_in_produce(provider: TracerProvider, error: Exception) -> Pipeline[Any]:
    """Return four stages whose feeder raises in ``produce()``, before it gives an iterator."""
    feeder = RaisingProduceFeeder(error, name=FEEDER_NAME, description=DESCRIPTION)
    return four_stages(provider, feeder=feeder)


def failing_in_a_step(provider: TracerProvider, error: Exception) -> Pipeline[Any]:
    """Return four stages whose feeder raises in the second step of its iterator."""
    feeder = RaisingFeeder(MESSAGES, SECOND_CALL, error, name=FEEDER_NAME, description=DESCRIPTION)
    return four_stages(provider, feeder=feeder)


def failing_in_the_splitter(provider: TracerProvider, error: Exception) -> Pipeline[Any]:
    """Return four stages whose splitter raises in its second ``handle()`` call."""
    splitter = RaisingSplitter(SECOND_CALL, error, name=SPLITTER_NAME, description=DESCRIPTION)
    return four_stages(provider, splitter=splitter)


def failing_in_the_processor(provider: TracerProvider, error: Exception) -> Pipeline[Any]:
    """Return four stages whose processor raises in its second ``handle()`` call."""
    processor = RaisingProcessor(SECOND_CALL, error, name=PROCESSOR_NAME, description=DESCRIPTION)
    return four_stages(provider, processor=processor)


def failing_in_the_collector(provider: TracerProvider, error: Exception) -> Pipeline[Any]:
    """Return four stages whose collector raises in its second ``handle()`` call."""
    collector = RaisingCollector(
        SECOND_CALL, error, HandlerMethod.HANDLE, name=COLLECTOR_NAME, description=DESCRIPTION
    )
    return four_stages(provider, collector=collector)


def failing_in_finish(provider: TracerProvider, error: Exception) -> Pipeline[Any]:
    """Return four stages whose collector raises in ``finish()``."""
    collector = RaisingCollector(
        FIRST_CALL, error, HandlerMethod.FINISH, name=COLLECTOR_NAME, description=DESCRIPTION
    )
    return four_stages(provider, collector=collector)


# A failing call in each handler role: the role and the method of the call, and what builds
# four stages in which the call raises a given exception.
FAILING_CALLS = [
    (HandlerRole.FEEDER, HandlerMethod.PRODUCE, failing_in_produce),
    (HandlerRole.FEEDER, HandlerMethod.PRODUCE, failing_in_a_step),
    (HandlerRole.SPLITTER, HandlerMethod.HANDLE, failing_in_the_splitter),
    (HandlerRole.PROCESSOR, HandlerMethod.HANDLE, failing_in_the_processor),
    (HandlerRole.COLLECTOR, HandlerMethod.HANDLE, failing_in_the_collector),
    (HandlerRole.COLLECTOR, HandlerMethod.FINISH, failing_in_finish),
]


def calls_of_stage(spans: Iterable[ReadableSpan], stage_index: int) -> list[ReadableSpan]:
    """Return the call spans of one stage among finished spans, in the order of the spans."""
    return [
        span
        for span in call_spans_of(spans)
        if attribute(span, SpanAttribute.STAGE_INDEX) == stage_index
    ]


def failed_spans(spans: Iterable[ReadableSpan]) -> list[ReadableSpan]:
    """Return the spans with the status ``ERROR`` among finished spans, in their order."""
    return [span for span in spans if span.status.status_code is StatusCode.ERROR]


def a_feeder_step_has_failed(exporter: InMemorySpanExporter) -> bool:
    """Tell whether the outer span of a failed feeder step has ended: the failure is recorded."""
    return bool(failed_spans(outer_spans_of(exporter.get_finished_spans())))


def one_at_a_time(spans: Sequence[ReadableSpan]) -> bool:
    """Tell whether each span, in the order the spans ended, ended before the next one started."""
    for earlier, later in pairwise(spans):
        assert earlier.end_time is not None
        assert later.start_time is not None
        if earlier.end_time > later.start_time:
            return False
    return True


def test_build_error_text_holds_exactly_the_nine_texts_in_order() -> None:
    assert list(BuildErrorText) == list(BUILD_ERROR_TEXTS)


@pytest.mark.parametrize(
    ("text", "written_out"),
    BUILD_ERROR_TEXTS.items(),
    ids=[text.name for text in BUILD_ERROR_TEXTS],
)
def test_a_build_error_text_with_its_parts_filled_in_is_the_text_of_its_rule(
    text: BuildErrorText, written_out: str
) -> None:
    assert build_message(text, role=TEXT_ROLE, h=quoted(TEXT_NAME)) == written_out


@pytest.mark.parametrize("owned", PUBLISHED)
def test_the_library_publishes_each_name_as_the_object_of_its_private_module(
    owned: type[object],
) -> None:
    assert getattr(yapypl, owned.__name__) is owned


@pytest.mark.parametrize("error", [PipelineBuildError, PipelineRunError])
def test_an_error_class_derives_directly_from_exception_and_from_nothing_else(
    error: type[Exception],
) -> None:
    assert error.__bases__ == (Exception,)


def test_run_is_a_coroutine_function() -> None:
    assert inspect.iscoroutinefunction(Pipeline.run)


def test_every_add_method_returns_the_same_pipeline() -> None:
    pipeline = Pipeline(PIPELINE_NAME)

    returned = [ADD[role](pipeline, NAMES[role], DESCRIPTION) for role in FOUR_STAGES]

    assert all(each is pipeline for each in returned)


@pytest.mark.anyio
async def test_run_has_the_type_of_the_result_of_the_collector() -> None:
    feeder = ListFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION)
    unfinished = Pipeline(PIPELINE_NAME).add_feeder(feeder)
    pipeline = unfinished.add_collector(ListCollector(name=COLLECTOR_NAME, description=DESCRIPTION))

    with anyio.fail_after(DEADLINE_SECONDS):
        result = assert_type(await pipeline.run(), list[StubMessage])

        assert_type(unfinished, Pipeline[object])
        assert result == list(MESSAGES)


def test_an_empty_pipeline_name_is_rejected() -> None:
    with pytest.raises(PipelineBuildError) as raised:
        Pipeline(EMPTY)

    assert str(raised.value) == error_message(BuildErrorText.EMPTY_PIPELINE_NAME)


@pytest.mark.anyio
async def test_a_blank_name_or_description_is_not_empty() -> None:
    pipeline = (
        Pipeline(BLANK)
        .add_feeder(ListFeeder(MESSAGES, name=BLANK, description=BLANK))
        .add_collector(ListCollector(name=COLLECTOR_NAME, description=BLANK))
    )

    with anyio.fail_after(DEADLINE_SECONDS):
        assert await pipeline.run() == list(MESSAGES)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("roles", "missing"),
    [
        ((HandlerRole.FEEDER,), (HandlerRole.COLLECTOR,)),
        ((HandlerRole.FEEDER, HandlerRole.PROCESSOR), (HandlerRole.COLLECTOR,)),
        (SMALLEST, ()),
    ],
)
async def test_a_second_feeder_is_rejected_also_after_the_collector_and_changes_nothing(
    span_exporter: ProviderAndExporter,
    roles: tuple[HandlerRole, ...],
    missing: tuple[HandlerRole, ...],
) -> None:
    provider, exporter = span_exporter
    pipeline = pipeline_with(provider, *roles)

    with pytest.raises(PipelineBuildError) as raised:
        add_feeder(pipeline, REJECTED_NAME, DESCRIPTION)
    add_stubs(pipeline, *missing)

    assert str(raised.value) == build_message(BuildErrorText.FEEDER_NOT_FIRST)
    assert await stages_of_run(pipeline, exporter) == stage_names(*roles, *missing)


@pytest.mark.anyio
@pytest.mark.parametrize("role", LATER_ROLES)
async def test_a_stage_before_the_feeder_is_rejected_and_the_pipeline_stays_empty(
    span_exporter: ProviderAndExporter, role: HandlerRole
) -> None:
    provider, exporter = span_exporter
    pipeline = pipeline_with(provider)

    with pytest.raises(PipelineBuildError) as raised:
        ADD[role](pipeline, REJECTED_NAME, DESCRIPTION)
    add_stubs(pipeline, *SMALLEST)

    assert str(raised.value) == build_message(
        BuildErrorText.NO_FEEDER, role=role, h=quoted(REJECTED_NAME)
    )
    assert await stages_of_run(pipeline, exporter) == stage_names(*SMALLEST)


@pytest.mark.anyio
@pytest.mark.parametrize("role", LATER_ROLES)
async def test_a_stage_after_the_collector_is_rejected_and_changes_nothing(
    span_exporter: ProviderAndExporter, role: HandlerRole
) -> None:
    provider, exporter = span_exporter
    pipeline = pipeline_with(provider, *SMALLEST)

    with pytest.raises(PipelineBuildError) as raised:
        ADD[role](pipeline, REJECTED_NAME, DESCRIPTION)

    assert str(raised.value) == build_message(
        BuildErrorText.AFTER_COLLECTOR, role=role, h=quoted(REJECTED_NAME)
    )
    assert await stages_of_run(pipeline, exporter) == stage_names(*SMALLEST)


@pytest.mark.anyio
@pytest.mark.parametrize("role", list(HandlerRole))
async def test_a_handler_with_an_empty_name_is_rejected_by_each_add_method_and_changes_nothing(
    span_exporter: ProviderAndExporter, role: HandlerRole
) -> None:
    provider, exporter = span_exporter
    before = () if role is HandlerRole.FEEDER else (HandlerRole.FEEDER,)
    pipeline = pipeline_with(provider, *before)

    with pytest.raises(PipelineBuildError) as raised:
        ADD[role](pipeline, EMPTY, DESCRIPTION)
    add_stubs(pipeline, *SMALLEST[len(before) :])

    assert str(raised.value) == build_message(BuildErrorText.EMPTY_HANDLER_NAME, role=role)
    assert await stages_of_run(pipeline, exporter) == stage_names(*SMALLEST)


@pytest.mark.anyio
@pytest.mark.parametrize("role", list(HandlerRole))
async def test_a_handler_with_an_empty_description_is_rejected_by_each_add_method(
    span_exporter: ProviderAndExporter, role: HandlerRole
) -> None:
    provider, exporter = span_exporter
    before = () if role is HandlerRole.FEEDER else (HandlerRole.FEEDER,)
    pipeline = pipeline_with(provider, *before)

    with pytest.raises(PipelineBuildError) as raised:
        ADD[role](pipeline, REJECTED_NAME, EMPTY)
    add_stubs(pipeline, *SMALLEST[len(before) :])

    assert str(raised.value) == build_message(
        BuildErrorText.EMPTY_DESCRIPTION, role=role, h=quoted(REJECTED_NAME)
    )
    assert await stages_of_run(pipeline, exporter) == stage_names(*SMALLEST)


@pytest.mark.anyio
@pytest.mark.parametrize("used", [HandlerRole.FEEDER, HandlerRole.PROCESSOR])
@pytest.mark.parametrize("role", LATER_ROLES)
async def test_a_handler_with_a_name_already_used_is_rejected_and_changes_nothing(
    span_exporter: ProviderAndExporter, role: HandlerRole, used: HandlerRole
) -> None:
    provider, exporter = span_exporter
    pipeline = pipeline_with(provider, HandlerRole.FEEDER, HandlerRole.PROCESSOR)

    with pytest.raises(PipelineBuildError) as raised:
        ADD[role](pipeline, NAMES[used], DESCRIPTION)
    add_stubs(pipeline, HandlerRole.COLLECTOR)

    assert str(raised.value) == build_message(
        BuildErrorText.DUPLICATE_HANDLER_NAME, h=quoted(NAMES[used])
    )
    assert await stages_of_run(pipeline, exporter) == stage_names(
        HandlerRole.FEEDER, HandlerRole.PROCESSOR, HandlerRole.COLLECTOR
    )


@pytest.mark.parametrize(
    ("roles", "text"),
    [
        pytest.param((), BuildErrorText.NO_FEEDER, id=BuildErrorText.NO_FEEDER.name),
        pytest.param(
            SMALLEST, BuildErrorText.AFTER_COLLECTOR, id=BuildErrorText.AFTER_COLLECTOR.name
        ),
    ],
)
@pytest.mark.parametrize("role", LATER_ROLES)
def test_an_order_rule_is_checked_before_the_rules_of_the_handler(
    role: HandlerRole, roles: tuple[HandlerRole, ...], text: BuildErrorText
) -> None:
    pipeline = pipeline_with(None, *roles)

    with pytest.raises(PipelineBuildError) as raised:
        ADD[role](pipeline, EMPTY, EMPTY)

    assert str(raised.value) == build_message(text, role=role, h=quoted(EMPTY))


@pytest.mark.parametrize(
    ("name", "description"),
    [(EMPTY, EMPTY), (FEEDER_NAME, DESCRIPTION)],
    ids=["empty", "used name"],
)
def test_the_feeder_rule_is_checked_before_the_rules_of_a_second_feeder(
    name: str, description: str
) -> None:
    pipeline = pipeline_with(None, HandlerRole.FEEDER)

    with pytest.raises(PipelineBuildError) as raised:
        add_feeder(pipeline, name, description)

    assert str(raised.value) == build_message(BuildErrorText.FEEDER_NOT_FIRST)


def test_the_rules_of_a_handler_are_checked_in_the_order_name_description_used_name() -> None:
    pipeline = pipeline_with(None, HandlerRole.FEEDER)

    with pytest.raises(PipelineBuildError) as without_both:
        add_processor(pipeline, EMPTY, EMPTY)
    with pytest.raises(PipelineBuildError) as used_without_description:
        add_processor(pipeline, FEEDER_NAME, EMPTY)

    assert str(without_both.value) == build_message(
        BuildErrorText.EMPTY_HANDLER_NAME, role=HandlerRole.PROCESSOR
    )
    assert str(used_without_description.value) == build_message(
        BuildErrorText.EMPTY_DESCRIPTION, role=HandlerRole.PROCESSOR, h=quoted(FEEDER_NAME)
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("roles", "missing"),
    [
        ((), SMALLEST),
        ((HandlerRole.FEEDER,), (HandlerRole.COLLECTOR,)),
        ((HandlerRole.FEEDER, HandlerRole.PROCESSOR), (HandlerRole.COLLECTOR,)),
        ((HandlerRole.FEEDER, HandlerRole.SPLITTER), (HandlerRole.COLLECTOR,)),
    ],
)
async def test_an_incomplete_pipeline_calls_no_handler_and_can_still_be_completed_and_run(
    span_exporter: ProviderAndExporter,
    roles: tuple[HandlerRole, ...],
    missing: tuple[HandlerRole, ...],
) -> None:
    provider, exporter = span_exporter
    pipeline = pipeline_with(provider, *roles)

    with pytest.raises(PipelineBuildError) as raised:
        await pipeline.run()
    spans_of_the_rejected_run = exporter.get_finished_spans()
    add_stubs(pipeline, *missing)

    assert str(raised.value) == build_message(BuildErrorText.INCOMPLETE)
    assert spans_of_the_rejected_run == ()
    assert await stages_of_run(pipeline, exporter) == stage_names(*roles, *missing)


@pytest.mark.anyio
@pytest.mark.parametrize("failing", [False, True])
@pytest.mark.parametrize("call", STARTED_CALLS)
async def test_a_pipeline_whose_run_ended_rejects_every_add_and_a_second_run(
    span_exporter: ProviderAndExporter, call: HandlerRole | None, failing: bool
) -> None:
    provider, exporter = span_exporter
    feeder: FeederHandler[StubMessage] = (
        RaisingProduceFeeder(ValueError(ERROR_TEXT), name=FEEDER_NAME, description=DESCRIPTION)
        if failing
        else ListFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION)
    )
    pipeline = four_stages(provider, feeder=feeder)
    run = PipelineRun(pipeline)
    with anyio.fail_after(DEADLINE_SECONDS):
        await run.run()
    spans_of_the_run = exporter.get_finished_spans()

    with pytest.raises(PipelineBuildError) as raised:
        await call_again(pipeline, call)

    assert isinstance(run.error, PipelineRunError) is failing
    assert str(raised.value) == build_message(BuildErrorText.ALREADY_STARTED)
    assert exporter.get_finished_spans() == spans_of_the_run


@pytest.mark.anyio
@pytest.mark.parametrize("call", STARTED_CALLS)
async def test_a_pipeline_whose_run_is_in_progress_rejects_every_add_and_a_second_run(
    span_exporter: ProviderAndExporter, call: HandlerRole | None
) -> None:
    provider, exporter = span_exporter
    feeder = BlockingFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION)
    pipeline = Pipeline(PIPELINE_NAME, tracer_provider=provider).add_feeder(feeder)
    run = PipelineRun(add_stubs(pipeline, HandlerRole.COLLECTOR))

    # A failed assertion inside the task group cancels the run, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                assert await entered(feeder)
                feeder.entered.clear()

                with pytest.raises(PipelineBuildError) as raised:
                    await call_again(pipeline, call)
                await anyio.wait_all_tasks_blocked()

                assert str(raised.value) == build_message(BuildErrorText.ALREADY_STARTED)
                assert not feeder.entered.is_set()
                assert exporter.get_finished_spans() == ()
                assert not run.ended
            finally:
                feeder.release.set()

    assert run.results == [list(MESSAGES)]
    assert stage_names_in(exporter.get_finished_spans()) == stage_names(*SMALLEST)


@pytest.mark.anyio
@pytest.mark.parametrize("messages", [(), MESSAGES])
async def test_the_smallest_pipeline_returns_the_exact_result_of_its_one_finish_call(
    messages: tuple[StubMessage, ...],
) -> None:
    result = object()
    collector = RecordingCollector(result, name=COLLECTOR_NAME, description=DESCRIPTION)
    pipeline = (
        Pipeline(PIPELINE_NAME)
        .add_feeder(ListFeeder(messages, name=FEEDER_NAME, description=DESCRIPTION))
        .add_collector(collector)
    )

    with anyio.fail_after(DEADLINE_SECONDS):
        returned = await pipeline.run()

        assert returned is result
        assert collector.messages == list(messages)
        assert all(got is given for got, given in zip(collector.messages, messages, strict=True))
        assert collector.methods == [
            *([HandlerMethod.HANDLE] * len(messages)),
            HandlerMethod.FINISH,
        ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("middle", "texts"),
    [
        ((), TEXTS),
        ((HandlerRole.PROCESSOR,), UPPER_TEXTS),
        ((HandlerRole.SPLITTER,), WORDS),
        ((HandlerRole.PROCESSOR, HandlerRole.SPLITTER), UPPER_WORDS),
        ((HandlerRole.SPLITTER, HandlerRole.PROCESSOR), UPPER_WORDS),
    ],
)
async def test_messages_keep_the_feeder_order_and_parts_the_returned_order_in_any_stage_order(
    middle: tuple[HandlerRole, ...], texts: tuple[str, ...]
) -> None:
    pipeline = pipeline_with(None, HandlerRole.FEEDER, *middle, HandlerRole.COLLECTOR)

    with anyio.fail_after(DEADLINE_SECONDS):
        assert await pipeline.run() == [StubMessage(text) for text in texts]


@pytest.mark.anyio
async def test_a_pipeline_takes_several_processors_and_splitters(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    roles = (
        HandlerRole.FEEDER,
        HandlerRole.PROCESSOR,
        HandlerRole.SPLITTER,
        HandlerRole.SPLITTER,
        HandlerRole.PROCESSOR,
        HandlerRole.COLLECTOR,
    )
    names = [f"{NAMES[role]} {index}" for index, role in enumerate(roles)]
    pipeline = pipeline_with(provider)
    for role, name in zip(roles, names, strict=True):
        ADD[role](pipeline, name, DESCRIPTION)

    with anyio.fail_after(DEADLINE_SECONDS):
        assert await pipeline.run() == [StubMessage(word) for word in UPPER_WORDS]
    assert stage_names_in(exporter.get_finished_spans()) == dict(enumerate(names))


@pytest.mark.anyio
async def test_every_handler_call_runs_in_a_worker_thread_and_one_at_a_time_in_its_stage(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    result = object()
    feeder = RecordingFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION)
    splitter = RecordingSplitter(PARTS, name=SPLITTER_NAME, description=DESCRIPTION)
    processor = RecordingProcessor(name=PROCESSOR_NAME, description=DESCRIPTION)
    collector = RecordingCollector(result, name=COLLECTOR_NAME, description=DESCRIPTION)
    pipeline = four_stages(
        provider, feeder=feeder, splitter=splitter, processor=processor, collector=collector
    )

    with anyio.fail_after(DEADLINE_SECONDS):
        returned = await pipeline.run()
    spans = exporter.get_finished_spans()
    thread_idents = [
        *feeder.produce_thread_idents,
        *feeder.step_thread_idents,
        *splitter.thread_idents,
        *processor.thread_idents,
        *collector.thread_idents,
    ]
    part_count = len(MESSAGES) * len(PARTS)

    assert returned is result
    assert collector.messages == [
        StubMessage(part.text.upper()) for _ in MESSAGES for part in PARTS
    ]
    assert len(feeder.produce_thread_idents) == 1
    assert len(feeder.step_thread_idents) == len(MESSAGES) + 1
    assert len(splitter.thread_idents) == len(MESSAGES)
    assert len(processor.thread_idents) == part_count
    assert len(collector.thread_idents) == part_count + 1
    assert threading.get_ident() not in thread_idents
    assert len(call_spans_of(spans)) == len(thread_idents) - len(feeder.produce_thread_idents)
    assert all(
        one_at_a_time(calls_of_stage(spans, stage_index)) for stage_index in range(len(FOUR_STAGES))
    )


@pytest.mark.anyio
async def test_a_blocked_collector_holds_the_feeder_at_the_send_of_its_second_step(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    feeder = RecordingFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION)
    collector = BlockingCollector(name=COLLECTOR_NAME, description=DESCRIPTION)
    run = PipelineRun(Pipeline(PIPELINE_NAME).add_feeder(feeder).add_collector(collector))
    original_send = Producer.send
    started: list[Envelope] = []
    returned: list[Envelope] = []

    async def observe_send(producer: Producer, envelope: Envelope) -> None:
        started.append(envelope)
        await original_send(producer, envelope)
        returned.append(envelope)

    monkeypatch.setattr(Producer, Producer.send.__name__, observe_send)

    # A failed assertion inside the task group cancels the run, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                assert await entered(collector)
                await until(lambda: len(started) >= STEPS_WHILE_BLOCKED)
                await anyio.wait_all_tasks_blocked()

                # The collector holds the first message, and the second waits in the feeder's
                # send: the feeder takes no third step.
                assert [envelope.message for envelope in started] == list(
                    MESSAGES[:STEPS_WHILE_BLOCKED]
                )
                assert [envelope.message for envelope in returned] == list(
                    MESSAGES[: STEPS_WHILE_BLOCKED - 1]
                )
                assert len(feeder.step_thread_idents) == STEPS_WHILE_BLOCKED
                assert not run.ended
            finally:
                collector.release.set()

    assert run.results == [None]
    assert collector.messages == list(MESSAGES)
    assert len(feeder.step_thread_idents) == len(MESSAGES) + 1


@pytest.mark.anyio
@pytest.mark.parametrize(("role", "method", "failing_pipeline"), FAILING_CALLS)
async def test_a_failing_call_in_each_role_makes_run_raise_one_error_that_describes_the_call(
    span_exporter: ProviderAndExporter,
    role: HandlerRole,
    method: HandlerMethod,
    failing_pipeline: Callable[[TracerProvider, Exception], Pipeline[Any]],
) -> None:
    provider, exporter = span_exporter
    error = ValueError(ERROR_TEXT)
    failure = StageFailure(
        pipeline_name=PIPELINE_NAME,
        stage_index=FOUR_STAGES.index(role),
        role=role,
        handler_name=NAMES[role],
        method=method,
        cause=error,
    )
    pipeline = failing_pipeline(provider, error)

    with anyio.fail_after(DEADLINE_SECONDS), pytest.raises(PipelineRunError) as raised:
        await pipeline.run()
    spans = exporter.get_finished_spans()
    calls = call_spans_of(spans)
    (failed_call,) = failed_spans(calls)
    failed_outers = failed_spans(outer_spans_of(spans))

    assert type(raised.value) is PipelineRunError
    assert raised.value.args == (failure.description,)
    assert str(raised.value) == failure.description
    assert raised.value.__cause__ is error
    assert ERROR_TEXT not in str(raised.value)
    assert records_exception(failed_call, error)
    assert attribute(failed_call, SpanAttribute.HANDLER_METHOD) == method
    assert calls_of_stage(spans, failure.stage_index)[-1] is failed_call
    assert [
        span
        for span in calls
        if attribute(span, SpanAttribute.HANDLER_METHOD) == HandlerMethod.FINISH
    ] == ([failed_call] if method is HandlerMethod.FINISH else [])
    # A feeder step that the failure stopped has a failed outer span: always the failed step.
    assert failed_outers or role is not HandlerRole.FEEDER
    assert all(span.status.description == failure.description for span in failed_outers)


@pytest.mark.anyio
async def test_run_raises_the_first_failure_only_after_a_running_call_of_another_stage_returned(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    first_error = ValueError(ERROR_TEXT)
    second_error = RuntimeError(OTHER_ERROR_TEXT)
    feeder = RaisingFeeder(
        MESSAGES, SECOND_CALL, first_error, name=FEEDER_NAME, description=DESCRIPTION
    )
    processor = BlockingProcessor(second_error, name=PROCESSOR_NAME, description=DESCRIPTION)
    collector = RecordingCollector(None, name=COLLECTOR_NAME, description=DESCRIPTION)
    run = PipelineRun(
        Pipeline(PIPELINE_NAME, tracer_provider=provider)
        .add_feeder(feeder)
        .add_processor(processor)
        .add_collector(collector)
    )

    # A failed assertion inside the task group cancels the run, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                # The feeder fails in its second step, while the processor handles the first
                # message in its worker thread.
                assert await entered(processor)
                await until(lambda: a_feeder_step_has_failed(exporter))
                await anyio.wait_all_tasks_blocked()

                assert not run.ended
            finally:
                processor.release.set()

    failure = StageFailure(
        pipeline_name=PIPELINE_NAME,
        stage_index=FEEDER_INDEX,
        role=feeder.role,
        handler_name=feeder.name,
        method=HandlerMethod.PRODUCE,
        cause=first_error,
    )
    feeder_call, processor_call = failed_spans(call_spans_of(exporter.get_finished_spans()))
    assert type(run.error) is PipelineRunError
    assert str(run.error) == failure.description
    assert run.error.__cause__ is first_error
    assert records_exception(feeder_call, first_error)
    assert records_exception(processor_call, second_error)
    assert collector.methods == []


@pytest.mark.anyio
async def test_a_run_cancelled_during_a_handler_call_waits_for_the_call_and_calls_no_finish(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    processor = BlockingProcessor(name=PROCESSOR_NAME, description=DESCRIPTION)
    collector = RecordingCollector(None, name=COLLECTOR_NAME, description=DESCRIPTION)
    run = PipelineRun(four_stages(provider, processor=processor, collector=collector))

    # A failed assertion inside the task group cancels the run, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                assert await entered(processor)
                run.scope.cancel()
                await anyio.wait_all_tasks_blocked()

                assert not run.ended
            finally:
                processor.release.set()

    (handle,) = calls_of_stage(
        exporter.get_finished_spans(), FOUR_STAGES.index(HandlerRole.PROCESSOR)
    )
    assert run.cancelled
    assert run.error is None
    assert run.results == []
    assert handle.status.status_code is StatusCode.UNSET
    assert collector.methods == []


@pytest.mark.anyio
async def test_a_run_cancelled_during_a_feeder_step_ends_the_outer_span_of_the_step_as_cancelled(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    feeder = BlockingFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION)
    run = PipelineRun(four_stages(provider, feeder=feeder))

    # A failed assertion inside the task group cancels the run, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                assert await entered(feeder)
                run.scope.cancel()
                await anyio.wait_all_tasks_blocked()

                assert not run.ended
            finally:
                feeder.release.set()

    (outer,) = outer_spans_of(exporter.get_finished_spans())
    assert run.cancelled
    assert outer.status.status_code is StatusCode.ERROR
    assert outer.status.description == RunControl(PIPELINE_NAME).stop_description()


@pytest.mark.anyio
async def test_a_run_cancelled_during_a_call_that_then_raises_stays_cancelled(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    error = ValueError(ERROR_TEXT)
    processor = BlockingProcessor(error, name=PROCESSOR_NAME, description=DESCRIPTION)
    collector = RecordingCollector(None, name=COLLECTOR_NAME, description=DESCRIPTION)
    run = PipelineRun(four_stages(provider, processor=processor, collector=collector))

    # A failed assertion inside the task group cancels the run, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                assert await entered(processor)
                run.scope.cancel()
                await anyio.wait_all_tasks_blocked()

                assert not run.ended
            finally:
                processor.release.set()

    (handle,) = calls_of_stage(
        exporter.get_finished_spans(), FOUR_STAGES.index(HandlerRole.PROCESSOR)
    )
    assert run.cancelled
    assert run.error is None
    assert run.results == []
    assert handle.status.status_code is StatusCode.ERROR
    assert records_exception(handle, error)
    assert collector.methods == []


@pytest.mark.anyio
async def test_a_run_cancelled_after_a_failure_while_another_call_still_runs_stays_cancelled(
    span_exporter: ProviderAndExporter,
) -> None:
    provider, exporter = span_exporter
    feeder = RaisingFeeder(
        MESSAGES, SECOND_CALL, ValueError(ERROR_TEXT), name=FEEDER_NAME, description=DESCRIPTION
    )
    processor = BlockingProcessor(name=PROCESSOR_NAME, description=DESCRIPTION)
    collector = RecordingCollector(None, name=COLLECTOR_NAME, description=DESCRIPTION)
    run = PipelineRun(
        Pipeline(PIPELINE_NAME, tracer_provider=provider)
        .add_feeder(feeder)
        .add_processor(processor)
        .add_collector(collector)
    )

    # A failed assertion inside the task group cancels the run, so the test cannot hang.
    with anyio.fail_after(DEADLINE_SECONDS):
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(run.run)
            try:
                # The feeder fails in its second step while the processor handles the first
                # message; the run is then cancelled from outside before that call returns.
                assert await entered(processor)
                await until(lambda: a_feeder_step_has_failed(exporter))
                run.scope.cancel()
                await anyio.wait_all_tasks_blocked()

                assert not run.ended
            finally:
                processor.release.set()

    assert run.cancelled
    assert run.error is None
    assert run.results == []
    assert collector.methods == []


@pytest.mark.anyio
async def test_cancelling_the_asyncio_task_of_a_run_waits_for_the_call_and_propagates() -> None:
    collector = BlockingCollector(name=COLLECTOR_NAME, description=DESCRIPTION)
    pipeline = (
        Pipeline(PIPELINE_NAME)
        .add_feeder(ListFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION))
        .add_collector(collector)
    )
    # The cancellation of an asyncio application: the task that awaits the run is cancelled
    # itself, without a cancel scope of AnyIO.
    task = asyncio.create_task(pipeline.run())

    with anyio.fail_after(DEADLINE_SECONDS):
        try:
            entered_the_call = await entered(collector)
            task.cancel()
            await anyio.wait_all_tasks_blocked()
            done_before_the_release = task.done()
        finally:
            collector.release.set()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert entered_the_call
        assert not done_before_the_release
        assert task.cancelled()
        assert collector.methods == [HandlerMethod.HANDLE]


@pytest.mark.anyio
async def test_a_run_that_is_cancelled_before_it_starts_calls_no_handler_and_propagates() -> None:
    feeder = RecordingFeeder(MESSAGES, name=FEEDER_NAME, description=DESCRIPTION)
    collector = RecordingCollector(None, name=COLLECTOR_NAME, description=DESCRIPTION)
    run = PipelineRun(four_stages(None, feeder=feeder, collector=collector))
    run.scope.cancel()

    with anyio.fail_after(DEADLINE_SECONDS):
        await run.run()

    assert run.cancelled
    assert run.error is None
    assert run.results == []
    assert feeder.produce_thread_idents == []
    assert collector.methods == []
