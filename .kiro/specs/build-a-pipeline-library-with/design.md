# Design: yapypl, a pipeline library with built-in OpenTelemetry tracing

## 1. Overview

yapypl runs a linear pipeline in one process: a feeder, processors and splitters, and a collector. Each stage is one AnyIO task. Neighbouring stages are connected by AnyIO memory object streams with `max_buffer_size=0`; a `Producer` wraps each send end and a `Consumer` each receive end, so stages never touch the AnyIO stream API. Every handler method runs in a worker thread inside its own call span. The feeder stage opens a short outer span for every feeder step; that span is the root of the message's trace. Its W3C Trace Context travels with the message in a private envelope, and every later call span on the message's path is a child of that span.

The design keeps the model of `rag-chunking-study`'s pipeline package (builder, `Stage` base as the one place that calls a handler, threads, rendezvous streams, end of input by closing the stream). It adds the splitter, the tracing described in Requirements 5–7, the readable span formatter of Requirement 14, and the message formats of Requirement 13.

How the design meets the requirements, by section:

| Requirement | Where |
| --- | --- |
| 1 Build a pipeline | §5 |
| 2 Handlers | §4 |
| 3 Run a pipeline | §5, §6 |
| 4 Failures and cancellation | §6.5, §9 |
| 5, 6 Traces, outer spans, call spans | §7 |
| 7 Tracing configuration and privacy | §7.1, §7.6 |
| 8 Package and dependencies | §3, §10.1 |
| 9 Tests | §11 |
| 10 Automated checks | §10.2–§10.5 |
| 11 Entry points | §10.6 |
| 12 Examples | §12 |
| 13 No magic strings, message formats | §8 |
| 14 Readable span lines | §7.7 |

## 2. Design decisions

Yuri decided all seven on 2026-11-30. Numbers are referenced from the rest of the document.

- **D1. Module split (approved).** One public module `yapypl` with four nested, private modules: `_core`, `_handler`, `_tracing` and `_stage` (§3). Reason: each has its own responsibility and contract (AD-4), and the split gives import-linter real boundaries to check (AD-6, PY-3.2).
- **D2. Producer and Consumer (Yuri's ruling).** The pipeline creates one AnyIO memory object stream per pair of neighbouring stages. A `Producer` wraps its send end and a `Consumer` its receive end (§6.2). Hidden dependency (implementation rule 8): the AnyIO stream API. Benefit: stage code reads in pipeline terms, and a later change of transport, or spans around sending and receiving, touches only these two classes.
- **D3. One file per stage role (approved).** `_feeder.py`, `_processor.py`, `_splitter.py` and `_collector.py` sit beside the `Stage` base in `_stage.py`. Reason: each role has its own loop and its own reason to change. A small private helper may live in the file of the class it serves.
- **D4. Message formats (approved)** (§8.1). The common format is `[yapypl] <LABEL> <body>`, with names quoted in single quotes. The four kinds use the labels `ERROR`, `WARNING`, `INFO` and `OUTPUT`. Info and log lines carry `key=value` fields.
- **D5. Typing of `format_span` (approved).** The parameter is annotated with the SDK's `ReadableSpan`, imported only under `TYPE_CHECKING`. This adds no public name (8.6) and no runtime dependency (14.8). Python 3.14 evaluates annotations lazily, so the module imports without the SDK.
- **D6. Generics (approved).** The handler base classes are generic in their message types (`ProcessorHandler[InT, OutT]`). `Pipeline` is generic in its result type: `add_collector` returns `Pipeline[ResultT]`, so `await pipeline.run()` is typed. Neighbouring stages are not checked against each other, which stays out of scope.
- **D7. No patch pin (Yuri's ruling).** `.python-version` stays `3.14`, without a patch release. For this project this overrides the patch pin of PY-10. `requires-python` stays `>=3.14` (8.1).

## 3. Modules and layout

### 3.1 Module declaration (AD-6)

| Module | Package | Responsibility | Published interface | Consumers |
| --- | --- | --- | --- | --- |
| yapypl | `src/yapypl/` | The library: builder, run, errors and the public API | `Pipeline`, `Message`, `FeederHandler`, `ProcessorHandler`, `SplitterHandler`, `CollectorHandler`, `PipelineBuildError`, `PipelineRunError`, `format_span` | Applications, examples |
| yapypl._core | `src/yapypl/_core/` | Shared lower level: the library name and the message formats of Requirement 13.4 | `LIBRARY_NAME`, `MessageKind`, `format_message`, `error_message`, `warning_message`, `log_line`, `output_message`, `quoted` | `_tracing`, `_stage`, root files |
| yapypl._handler | `src/yapypl/_handler/` | The contracts an application implements: `Message`, the four handler base classes, handler roles and methods | `Message`, `Handler`, `FeederHandler`, `ProcessorHandler`, `SplitterHandler`, `CollectorHandler`, `HandlerRole`, `HandlerMethod` | `_stage`, root files |
| yapypl._tracing | `src/yapypl/_tracing/` | Everything OpenTelemetry: span names, attribute keys, outer and call spans, the W3C carrier, `format_span` | listed in §7.8 | `_stage`, root files |
| yapypl._stage | `src/yapypl/_stage/` | Running one stage: the one place that calls a handler, the stage loops, the producer and consumer ends of the streams, the envelope, run control and stage failures | `FeederStage`, `ProcessorStage`, `SplitterStage`, `CollectorStage`, `Producer`, `Consumer`, `Envelope`, `RunControl`, `StageFailure` | `_pipeline.py` |

Test code: the repository-root `tests/` package only (PY-4.1). `examples/` is user code, not a module.

### 3.2 Layers

```mermaid
graph TD
  root["yapypl: _pipeline.py, _errors.py, __init__.py"] --> stage["_stage"]
  root --> handler["_handler"]
  root --> tracing["_tracing"]
  root --> core["_core"]
  stage --> handler
  stage --> tracing
  stage --> core
  tracing --> core
  handler -.->|no dependency| tracing
```

From top to bottom: `_pipeline : _errors` → `_stage` → `_tracing | _handler` → `_core`. `_tracing` and `_handler` are independent siblings. `_tracing` receives a handler's role, name and description as plain strings, so it never imports `_handler`.

### 3.3 File layout

Every file below is part of the design. Implementation rule (Yuri, 2026-11-29): during execution, a file or place that is not listed here needs Yuri's decision first.

```text
src/yapypl/
├── __init__.py            publishes the nine public names (§4.1)
├── py.typed
├── _pipeline.py           Pipeline: builder rules, run(); build-error templates
├── _errors.py             PipelineBuildError, PipelineRunError
├── _core/
│   ├── __init__.py
│   └── _formats.py        LIBRARY_NAME, MessageKind, the common and four specific formats
├── _handler/
│   ├── __init__.py
│   └── _handler.py        Message, HandlerRole, HandlerMethod, Handler and the four bases
├── _tracing/
│   ├── __init__.py
│   ├── _names.py          span names, SpanAttribute keys, tracer name and version
│   ├── _spans.py          outer span, carrier, call span
│   └── _format.py         format_span and its line fields
└── _stage/
    ├── __init__.py
    ├── _envelope.py       Envelope
    ├── _producer.py       Producer: the sending end of a stream
    ├── _consumer.py       Consumer: the receiving end of a stream
    ├── _control.py        RunControl, StageFailure, failure and cancel descriptions
    ├── _stage.py          Stage base: the one place that calls a handler
    ├── _feeder.py         FeederStage
    ├── _processor.py      ProcessorStage
    ├── _splitter.py       SplitterStage
    └── _collector.py      CollectorStage
tests/
├── __init__.py
├── conftest.py            anyio backend, in-memory span exporter
├── stubs.py               stub messages and handlers
├── test_api.py            the public names (8.6, 8.7)
├── test_pipeline.py       Requirements 1, 3, 4 through Pipeline
├── test_tracing_config.py Requirement 7
├── _core/__init__.py, _core/test_formats.py
├── _handler/__init__.py, _handler/test_handler.py
├── _stage/__init__.py, _stage/harness.py, _stage/test_producer_consumer.py, _stage/test_feeder.py, _stage/test_processor.py, _stage/test_splitter.py, _stage/test_collector.py
└── _tracing/__init__.py, _tracing/test_spans.py, _tracing/test_format.py
examples/
├── hello_world.py
├── word_count.py
├── jsonl_to_csv.py
└── data/
    ├── words.txt
    └── orders.jsonl
.github/workflows/
└── checks.yml             the checks of §10.6 on GitHub Actions
```

Removed skeleton files: `src/yapypl/pipeline.py` and the whole `src/yapypl/stage/` package (`__init__.py`, `stage.py`, `feeder_stage.py`, `processor_stage.py`, `splitter_stage.py`, `collector_stage.py`, `message.py`, `handler.py`, `producer.py`, `consumer.py`). Their responsibilities move to the files above; `producer.py` and `consumer.py` become `_stage/_producer.py` and `_stage/_consumer.py` (D2).

After this design is approved, one task updates `docs/PROJECT_MAP.md` to this layout.

## 4. Handler contracts (`_handler`)

### 4.1 Public API

`src/yapypl/__init__.py` re-exports with same-name aliases (PY-1.2):

```python
from ._errors import PipelineBuildError as PipelineBuildError
from ._errors import PipelineRunError as PipelineRunError
from ._handler import CollectorHandler as CollectorHandler
from ._handler import FeederHandler as FeederHandler
from ._handler import Message as Message
from ._handler import ProcessorHandler as ProcessorHandler
from ._handler import SplitterHandler as SplitterHandler
from ._pipeline import Pipeline as Pipeline
from ._tracing import format_span as format_span
```

No other name is public (8.6, 8.7).

### 4.2 Types

```python
class Message:
    """Base class of application messages. The library reads none of its attributes."""

class HandlerRole(StrEnum):
    FEEDER = "feeder"
    PROCESSOR = "processor"
    SPLITTER = "splitter"
    COLLECTOR = "collector"

class HandlerMethod(StrEnum):
    PRODUCE = "produce"
    HANDLE = "handle"
    FINISH = "finish"

class Handler(ABC):
    _role: ClassVar[HandlerRole]
    def __init__(self, *, name: str, description: str) -> None: ...
    @property
    def role(self) -> str: ...          # the base class's _role
    @property
    def name(self) -> str: ...
    @property
    def description(self) -> str: ...

class FeederHandler[OutT: Message](Handler):          # _role = FEEDER
    @abstractmethod
    def produce(self) -> Iterator[OutT]: ...

class ProcessorHandler[InT: Message, OutT: Message](Handler):   # _role = PROCESSOR
    @abstractmethod
    def handle(self, message: InT) -> OutT: ...

class SplitterHandler[InT: Message, OutT: Message](Handler):    # _role = SPLITTER
    @abstractmethod
    def handle(self, message: InT) -> Sequence[OutT]: ...

class CollectorHandler[InT: Message, ResultT](Handler):         # _role = COLLECTOR
    @abstractmethod
    def handle(self, message: InT) -> None: ...
    @abstractmethod
    def finish(self) -> ResultT: ...
```

- Requirement 2.2–2.4: `role` comes from the base class's `_role`, and the constructor has no role parameter. `name` and `description` are required keyword-only arguments, so a handler cannot be created without them. Empty strings are rejected when the handler is added to a pipeline (1.6).
- `role` is typed `str` in the public signature: `HandlerRole` members are strings, and the enum stays inside the library.
- A subclass that defines its own `__init__` calls `super().__init__(name=..., description=...)`. The docstrings of the four bases say so.

## 5. Pipeline (`_pipeline.py`, `_errors.py`)

```python
class Pipeline[ResultT = object]:
    def __init__(self, name: str, *, tracer_provider: TracerProvider | None = None) -> None: ...
    def add_feeder(self, handler: FeederHandler[Any]) -> Self: ...
    def add_processor(self, handler: ProcessorHandler[Any, Any]) -> Self: ...
    def add_splitter(self, handler: SplitterHandler[Any, Any]) -> Self: ...
    def add_collector[NewResultT](self, handler: CollectorHandler[Any, NewResultT]) -> Pipeline[NewResultT]: ...
    async def run(self) -> ResultT: ...

class PipelineBuildError(Exception): ...
class PipelineRunError(Exception): ...
```

`TracerProvider` is the API type `opentelemetry.trace.TracerProvider`. `add_collector` returns the same object, cast to `Pipeline[NewResultT]` (1.2).

### 5.1 Build rules

The pipeline keeps an ordered list of handlers and a `started` flag. Every rule raises `PipelineBuildError` with an error message from §8.3:

| Check | When | Requirement |
| --- | --- | --- |
| empty pipeline name | constructor | 1.7 |
| `started` is set | every `add_*` and `run()` | 1.9 |
| the pipeline already has a stage | `add_feeder` | 1.3 |
| no feeder yet | `add_processor`, `add_splitter`, `add_collector` | 1.4 |
| a collector already | every `add_*` | 1.5 |
| empty handler name, empty description, duplicate name | every `add_*` | 1.6 |
| no feeder or no collector | `run()`, before any handler call | 1.8 |

`run()` sets `started` after the completeness check (1.8) passes. An incomplete pipeline can therefore still be completed and run.

### 5.2 Run

```mermaid
sequenceDiagram
  participant App
  participant Pipeline
  participant TG as AnyIO task group
  App->>Pipeline: await run()
  Pipeline->>Pipeline: checks, started = True
  Pipeline->>Pipeline: tracer = tracer_for(provider or global provider)
  Pipeline->>TG: open; RunControl.bind(tg.cancel_scope)
  Pipeline->>TG: start_soon(stage.run, ...) for every stage
  TG-->>Pipeline: all stages returned (or scope cancelled)
  alt RunControl.failure is set
    Pipeline-->>App: raise PipelineRunError(failure.description) from failure.cause
  else
    Pipeline-->>App: return collector_stage.result
  end
```

1. The pipeline creates one stream per pair of neighbouring stages, `anyio.create_memory_object_stream[Envelope](0)` (3.2), and wraps its send end in a `Producer` and its receive end in a `Consumer` (D2).
2. It takes the provider given to the constructor, or else `opentelemetry.trace.get_tracer_provider()` at this moment (7.2). From it, `_tracing.tracer_for` gets the tracer.
3. It builds the stages: `FeederStage`, then `ProcessorStage` or `SplitterStage` in order, then `CollectorStage`. Each gets its handler, its 0-based index, the pipeline name, the tracer, the shared `RunControl`, and its `Consumer` (all but the feeder) and `Producer` (all but the collector).
4. It opens a task group, binds the `RunControl` to the task group's cancel scope, and starts every stage (3.2).
5. When the task group exits: if `RunControl.failure` is set, it raises `PipelineRunError(failure.description) from failure.cause` (4.2). Otherwise it returns the collector stage's result (3.8). External cancellation propagates out of the task group unchanged (4.5).

The failing stage cancels the task group's own scope and returns normally (§6.5), so the task group raises no exception group (4.2).

## 6. Stages (`_stage`)

### 6.1 The one place that calls a handler

`Stage` is the base of the four stage classes. Its `_call` method is the only code that invokes a handler method:

```python
async def _call[T](
    self,
    method: HandlerMethod,
    invoke: Callable[[], T],
    parent: Context,
    message_index: int | None,
    annotate: Callable[[Span, T], None] | None = None,
) -> T:
```

1. `await anyio.lowlevel.checkpoint_if_cancelled()`, so that no new handler call starts after the run stops (4.1). One exception is accepted (Yuri's decision, 2026-11-30): a stop that arrives after this check, while AnyIO hands the call to the worker thread, does not prevent the call. The call runs, and its result is discarded.
2. It builds `CallSpanInfo`: pipeline name, handler role, name and description, stage index, method, this stage's count of calls of `method`, and the message index. It then increments the count.
3. `await anyio.to_thread.run_sync(run_in_call_span, tracer, info, parent, invoke, annotate)`. The handler runs in a worker thread, inside a call span that starts and ends in that thread (3.3, 6.9, 6.10). `abandon_on_cancel` keeps its default `False`, so the stage waits for the thread to return even when the run is cancelled (4.3, 4.5).
4. If `invoke` raises an `Exception`: `RunControl.fail(StageFailure(...))`, then it raises the private `HandlerFailedError`. `Stage.run` catches `HandlerFailedError` and returns.

`Stage.run` always closes the stage's `Producer` and `Consumer` in `finally`. On a failure, `RunControl.fail` has already cancelled the scope, so downstream stages see the cancellation and not an end of stream. The collector also checks for cancellation before `finish()` (§6.4), which keeps 4.1 true even if a closed stream is seen first.

### 6.2 Envelope, Producer and Consumer

```python
@dataclass(frozen=True, slots=True)
class Envelope:
    message: Message
    carrier: Mapping[str, str]      # W3C Trace Context of the outer span
    message_index: int              # index of the outer span's feeder message
    def with_message(self, message: Message) -> Envelope: ...   # same carrier and index

class Producer:
    def __init__(self, send: MemoryObjectSendStream[Envelope]) -> None: ...
    async def send(self, envelope: Envelope) -> None: ...   # waits until the next stage takes it (3.5)
    def close(self) -> None: ...                            # end of input for the next stage (3.7)

class Consumer:
    def __init__(self, receive: MemoryObjectReceiveStream[Envelope]) -> None: ...
    def __aiter__(self) -> AsyncIterator[Envelope]: ...     # ends when the previous stage closes its producer
    def close(self) -> None: ...
```

Handlers receive only `envelope.message` (6.3). Processors and splitters pass the carrier and index on unchanged with `with_message` (6.4). `Producer` and `Consumer` are the only code in `_stage` that uses the AnyIO stream API (D2).

### 6.3 Feeder stage

For each step, with `index` starting at 0:

1. `outer = open_outer_span(tracer, pipeline_name, index)`. This is the root of a new trace (5.2, 6.1, 6.2).
2. `step = await _call(PRODUCE, self._next, context_of(outer), index, annotate=mark_exhausted_step)`. On the first step, `_next` calls `handler.produce()` and keeps the iterator. Every step returns `next(iterator, END)`, where `END` is a private sentinel. `produce()` therefore runs in a worker thread inside the first step's call span.
3. `await anyio.lowlevel.checkpoint_if_cancelled()`.
4. If step 2 or 3 stopped the run (`HandlerFailedError`, or the backend's cancellation class), then `fail_outer_span(outer, control.stop_description())` and re-raise (6.13).
5. If `step is END`: `end_outer_span(outer, exhausted=True)` (6.8), close the producer, and return (3.7).
6. Otherwise: `envelope = Envelope(step, carrier_of(outer), index)`, then `end_outer_span(outer)` (6.11), then `await producer.send(envelope)` (3.5), then `index += 1`.

`mark_exhausted_step(span, step)` sets `yapypl.feeder.exhausted` on the call span when `step is END` (6.8).

### 6.4 Processor, splitter and collector stages

- **Processor:** `async for envelope in consumer`: `result = await _call(HANDLE, functools.partial(handler.handle, envelope.message), parent_context(envelope.carrier), envelope.message_index)`, then `await producer.send(envelope.with_message(result))`. After the loop it closes its producer (3.7).
- **Splitter:** the same, but `invoke` returns `tuple(handler.handle(message))`, so the parts are materialised in the worker thread. `annotate=mark_splitter_parts` sets `yapypl.splitter.parts` (6.7). The parts are then sent in order with the input's carrier and index (3.6, 6.4).
- **Collector:** `async for envelope in consumer`: `_call(HANDLE, ...)`. After the loop: `await anyio.lowlevel.checkpoint_if_cancelled()`, then `result = await _call(FINISH, handler.finish, root_context(), None)` (3.8, 3.9, 5.3). The result is kept for `Pipeline.run`.

The parent of every call span comes from the envelope's carrier only (6.5). `parent_context` extracts the carrier into an empty `Context`, never into the current one.

### 6.5 Run control and failures

```python
@dataclass(frozen=True, slots=True)
class StageFailure:
    pipeline_name: str
    stage_index: int
    role: str
    handler_name: str
    method: HandlerMethod
    cause: Exception
    @property
    def description(self) -> str: ...     # error message, §8.3

class RunControl:
    def __init__(self, pipeline_name: str) -> None: ...
    def bind(self, scope: CancelScope) -> None: ...
    def fail(self, failure: StageFailure) -> None: ...   # keeps the first failure, cancels the scope
    @property
    def failure(self) -> StageFailure | None: ...
    def stop_description(self) -> str: ...  # the failure's description, or the cancelled description
```

All stage tasks run on the event loop thread, so `RunControl` needs no lock. A second failure from a call that was already running is recorded on its own call span by `run_in_call_span` (6.12). `RunControl` ignores it, and the first failure wins (4.4).

`StageFailure.description` is the single owner of the text that names the failed handler. Both `PipelineRunError` (4.2) and the outer span's status description (6.13) use it.

## 7. Tracing (`_tracing`)

### 7.1 Tracer

`tracer_for(provider)` returns `provider.get_tracer(LIBRARY_NAME, importlib.metadata.version(LIBRARY_NAME))` (7.1). The library calls `set_tracer_provider` nowhere, creates no exporter and changes no global propagator (7.6). With no SDK configured, the global provider is the API's proxy, and every span is a no-op span (7.3).

### 7.2 Names (`_names.py`)

```python
def outer_span_name(pipeline_name: str) -> str: ...          # "message <pipeline name>"
def call_span_name(role: str, handler_name: str) -> str: ...  # "<handler role> <handler name>"

class SpanAttribute(StrEnum):      # values built from LIBRARY_NAME
    PIPELINE_NAME = "yapypl.pipeline.name"
    MESSAGE_INDEX = "yapypl.message.index"
    HANDLER_ROLE = "yapypl.handler.role"
    HANDLER_NAME = "yapypl.handler.name"
    HANDLER_DESCRIPTION = "yapypl.handler.description"
    HANDLER_METHOD = "yapypl.handler.method"
    STAGE_INDEX = "yapypl.stage.index"
    CALL_INDEX = "yapypl.call.index"
    SPLITTER_PARTS = "yapypl.splitter.parts"
    FEEDER_EXHAUSTED = "yapypl.feeder.exhausted"
```

In code, every value is `f"{LIBRARY_NAME}.<rest>"`, so the prefix is written once (13.2). The table shows the resulting values.

### 7.3 Outer span (`_spans.py`)

- `open_outer_span(tracer, pipeline_name, message_index) -> Span`: `tracer.start_span(outer_span_name(...), context=Context(), kind=SpanKind.INTERNAL, attributes={PIPELINE_NAME, MESSAGE_INDEX})`. The empty `Context()` makes it a trace root even when an application span is current (5.2).
- `context_of(span) -> Context`: `trace.set_span_in_context(span, Context())`.
- `carrier_of(span) -> dict[str, str]`: a module-level `TraceContextTextMapPropagator()` injects `traceparent`, plus `tracestate` when present, into a new dict (6.3). The propagator comes from `opentelemetry-api`; the global propagator is neither read nor changed.
- `end_outer_span(span, *, exhausted=False)`: sets `FEEDER_EXHAUSTED` when `exhausted` is true, then ends the span with status `UNSET` (6.8, 6.11).
- `fail_outer_span(span, description)`: `span.set_status(Status(StatusCode.ERROR, description))`, then `span.end()` (6.13).

### 7.4 Carrier back to a parent

- `parent_context(carrier) -> Context`: the same propagator's `extract(carrier, context=Context())` (6.5).
- `root_context() -> Context`: `Context()`, used for `finish()` (5.3).

### 7.5 Call span

```python
@dataclass(frozen=True, slots=True)
class CallSpanInfo:
    pipeline_name: str
    role: str
    handler_name: str
    description: str
    stage_index: int
    method: str
    call_index: int
    message_index: int | None

def run_in_call_span[T](
    tracer: Tracer,
    info: CallSpanInfo,
    parent: Context,
    invoke: Callable[[], T],
    annotate: Callable[[Span, T], None] | None,
) -> T:
    # runs in the worker thread
    with tracer.start_as_current_span(
        call_span_name(info.role, info.handler_name),
        context=parent,
        kind=SpanKind.INTERNAL,
        attributes=info.attributes(),   # 6.6; MESSAGE_INDEX only when message_index is not None
    ) as span:
        result = invoke()
        if annotate is not None:
            annotate(span, result)
        return result

def mark_splitter_parts(span: Span, parts: Sized) -> None: ...      # 6.7
def mark_feeder_exhausted(span: Span) -> None: ...                 # 6.8
```

`start_as_current_span` makes the call span current in the worker thread (6.10). Its defaults `record_exception=True` and `set_status_on_exception=True` record the exception event and set `ERROR` (6.12). The span starts right before `invoke` and ends right after it, so waiting on streams is outside it (6.9).

### 7.6 Privacy

`_tracing` writes only the attributes of §7.2 and the status descriptions of §8.3. No message, message `repr`, return value or result reaches a span (7.4). Exception events come from `record_exception`, which writes the exception type, message and traceback (7.5). The `PipelineRunError` docstring and the README's tracing section state that exception messages written by handlers reach the trace.

### 7.7 Readable span lines (`_format.py`)

```python
if TYPE_CHECKING:
    from opentelemetry.sdk.trace import ReadableSpan

def format_span(span: ReadableSpan) -> str: ...
```

`format_span` reads `span.name`, `span.start_time`, `span.end_time`, `span.status` and `span.attributes` (14.7). It picks the span kind from the attributes:

| Span | Recognised by | Fields, in order | Requirement |
| --- | --- | --- | --- |
| call span | `HANDLER_ROLE` present | `role`, `handler`, `stage`, `message` (absent for `finish()`), `duration_ms` | 14.2 |
| outer span | `PIPELINE_NAME` present, no `HANDLER_ROLE` | `pipeline`, `message`, `duration_ms` | 14.3 |
| any other span | neither | `span`, `duration_ms` | 14.4 |

- When `span.status.status_code` is `StatusCode.ERROR`, the field `status=ERROR` is appended. The value is `StatusCode.ERROR.name` (14.5).
- `duration_ms` is `(end_time - start_time) / 1_000_000`, written with three decimals. A span missing either time gets no duration field; spans the SDK exports always have both.
- The line is `log_line(fields) + os.linesep` (14.1, 14.6).
- No other attribute is shown, for example `example.order.id` (14.7).
- At runtime the module needs only the API: `StatusCode` comes from `opentelemetry.trace` (14.8, D5).

Example lines:

```text
[yapypl] INFO role=processor handler=upper stage=1 message=0 duration_ms=0.214
[yapypl] INFO role=collector handler=collect stage=2 duration_ms=0.031
[yapypl] INFO pipeline=hello-world message=0 duration_ms=0.402
[yapypl] INFO role=processor handler=total stage=1 message=3 duration_ms=0.188 status=ERROR
```

### 7.8 Published interface of `_tracing`

`tracer_for`, `open_outer_span`, `context_of`, `carrier_of`, `end_outer_span`, `fail_outer_span`, `parent_context`, `root_context`, `CallSpanInfo`, `run_in_call_span`, `mark_splitter_parts`, `mark_feeder_exhausted`, `format_span`, `SpanAttribute`, `outer_span_name`, `call_span_name`. Within `yapypl`, only `format_span` is published further.

### 7.9 Trace shape

```mermaid
graph TD
  O0["message chat (outer, root of trace 0)"] --> F0["feeder questions"]
  O0 --> P0["processor embed"]
  O0 --> P0b["processor answer"]
  O0 --> C0["collector print"]
  O1["message chat (outer, root of trace 1)"] --> F1["feeder questions"]
  O1 --> P1["processor embed"]
  FIN["collector print (finish, root of its own trace)"]
```

## 8. Message formats and named strings (`_core`, Requirement 13)

### 8.1 Formats (`_core/_formats.py`)

```python
LIBRARY_NAME = "yapypl"

class MessageKind(StrEnum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"
    OUTPUT = "OUTPUT"

def format_message(kind: MessageKind, body: str) -> str: ...      # common: "[yapypl] <KIND> <body>"
def error_message(text: str) -> str: ...                          # kind ERROR
def warning_message(text: str) -> str: ...                        # kind WARNING
def log_line(fields: Iterable[tuple[str, object]]) -> str: ...    # kind INFO; body "k1=v1 k2=v2"
def output_message(text: str) -> str: ...                         # kind OUTPUT
def quoted(name: str) -> str: ...                                 # "'name'"
```

- **Common format:** `[` + `LIBRARY_NAME` + `] ` + kind + ` ` + body. In a body, names are written with `quoted`, and there is no trailing full stop.
- **Log line values:** `str(value)`. A value that contains a space, `=`, `"`, `\` or a non-printable character (one that `str.isprintable()` rejects) is written as a JSON string: in double quotes, with `"`, `\`, line feed, carriage return and tab written as `\"`, `\\`, `\n`, `\r` and `\t`, and every other non-printable character as `\uXXXX`. A log line is therefore always one line, and no value can forge a line or act on the terminal. For example, an application span named `"load\nfile\x1b[2J"` (a line break and an ESC sequence) gives one line that shows the value as it arrived, as text:

  ```text
  [yapypl] INFO span="load\nfile\u001b[2J" duration_ms=0.210
  ```
- All four specific formats exist (13.4). This version produces error messages and log lines. Warning and output messages have no producer yet.

### 8.2 Named strings and their owners

| String | Name | Form | Owner |
| --- | --- | --- | --- |
| library name, also the tracer name and the attribute prefix | `LIBRARY_NAME` | constant | `_core` |
| `[yapypl] <KIND> <body>` | `format_message` | function | `_core` |
| `ERROR`, `WARNING`, `INFO`, `OUTPUT` | `MessageKind` | enum | `_core` |
| `key=value` joining and quoting | `log_line` | function | `_core` |
| `'name'` | `quoted` | function | `_core` |
| `feeder`, `processor`, `splitter`, `collector` | `HandlerRole` | enum | `_handler` |
| `produce`, `handle`, `finish` | `HandlerMethod` | enum | `_handler` |
| `message <pipeline name>` | `outer_span_name` | function | `_tracing` |
| `<handler role> <handler name>` | `call_span_name` | function | `_tracing` |
| the ten attribute keys | `SpanAttribute` | enum | `_tracing` |
| line fields `role`, `handler`, `stage`, `message`, `pipeline`, `span`, `duration_ms`, `status` | `LineField` | enum | `_tracing` |
| three-decimal duration format | `DURATION_FORMAT` | constant | `_tracing` |
| the failed-handler description | `FAILURE_TEMPLATE` | template | `_stage` |
| the cancelled description | `CANCELLED_TEMPLATE` | template | `_stage` |
| the nine build-error texts | `BuildErrorText` | enum of templates | `_pipeline.py` |

`traceparent` and `tracestate` are written by the OpenTelemetry propagator; yapypl code never writes them. The status value `ERROR` in a span line is `StatusCode.ERROR.name`.

### 8.3 Error message texts

Each text is built through `error_message`. `{p}` is `quoted(pipeline name)` and `{h}` is `quoted(handler name)`.

| Template | Text after `[yapypl] ERROR` | Requirement |
| --- | --- | --- |
| `FAILURE_TEMPLATE` | `pipeline {p}: {role} {h} (stage {index}) failed in {method}` | 4.2, 6.13 |
| `CANCELLED_TEMPLATE` | `pipeline {p}: run cancelled` | 6.13 |
| `EMPTY_PIPELINE_NAME` | `the pipeline name is empty` | 1.7 |
| `ALREADY_STARTED` | `pipeline {p}: a pipeline runs once; build a new one` | 1.9 |
| `FEEDER_NOT_FIRST` | `pipeline {p}: the feeder must be the first stage` | 1.3 |
| `NO_FEEDER` | `pipeline {p}: add a feeder before {role} {h}` | 1.4 |
| `AFTER_COLLECTOR` | `pipeline {p}: the collector must be the last stage; cannot add {role} {h}` | 1.5 |
| `EMPTY_HANDLER_NAME` | `pipeline {p}: a {role} has an empty name` | 1.6 |
| `EMPTY_DESCRIPTION` | `pipeline {p}: {role} {h} has an empty description` | 1.6 |
| `DUPLICATE_HANDLER_NAME` | `pipeline {p}: the handler name {h} is already used` | 1.6 |
| `INCOMPLETE` | `pipeline {p}: cannot run without a feeder and a collector` | 1.8 |

`PipelineRunError`'s text does not repeat the cause's message. The cause is kept in `__cause__`, and Python's traceback prints it.

## 9. Error handling and cancellation

| Event | What happens | Requirement |
| --- | --- | --- |
| a handler raises | the call span records the exception and gets `ERROR`; `RunControl` keeps the first failure and cancels the scope; the failing stage returns; no further handler call starts; `run()` raises `PipelineRunError` with `__cause__` | 4.1, 4.2, 6.12 |
| a feeder step raises | as above, and the step's outer span ends `ERROR` with the failure description | 6.13 |
| the run is cancelled from outside | stages stop at their next checkpoint; running threads finish first; a feeder step in progress ends its outer span `ERROR` with the cancelled description; the cancellation propagates out of `run()` | 4.3, 4.5, 6.13 |
| a second call fails while the first failure is handled | its call span records it; `RunControl` ignores it | 4.4 |
| `finish()` raises | a failure with method `finish` | 4.1, 4.2 |
| a build rule is broken | `PipelineBuildError` before any handler call | 1.3–1.9 |
| a handler raises a `BaseException` that is not an `Exception`, such as `SystemExit` or `asyncio.CancelledError` | outside the handler contract: a handler failure is an `Exception`. The run stops, but `run()` may raise something other than `PipelineRunError`, such as an exception group (Yuri's decision, 2026-11-30) | — |

## 10. Package, checks and entry points

### 10.1 `pyproject.toml`: project and dependencies

```toml
[project]
name = "yapypl"
version = "0.1.0"
description = "Yet another Python pipeline: a small in-process pipeline library with built-in tracing"
readme = "README.md"
authors = [{ name = "lissdx", email = "3389608+lissdx@users.noreply.github.com" }]
requires-python = ">=3.14"
classifiers = ["Programming Language :: Python :: 3.14"]
dependencies = [
    "anyio>=4.16.0",
    "opentelemetry-api>=1.45.2",
]

[dependency-groups]
dev = [
    "import-linter>=2.17",
    "opentelemetry-sdk>=1.45.2",
    "pyright[nodejs]>=1.1.414",
    "pytest>=9.2.0",
    "pytest-timeout>=2.4.0",
    "ruff>=0.17.6",
]
```

All eight packages are free and open source. Licenses and versions were checked on PyPI on 2026-11-29 and 2026-11-30: `anyio` MIT, `opentelemetry-api` and `opentelemetry-sdk` Apache-2.0, `import-linter` BSD-2-Clause, `pyright` MIT, `pytest` MIT, `pytest-timeout` MIT, `ruff` MIT. `pytest-timeout` was added after task 5 by Yuri's decision, the one dependency change outside task 1.3. `uv.lock` pins the exact versions (8.4, 8.5, 11.3, PY-8). The `[build-system]` table stays as it is.

### 10.2 Ruff (10.1)

```toml
[tool.ruff]
line-length = 100
target-version = "py314"
src = ["src", "tests"]
include = ["src/**/*.py", "tests/**/*.py", "examples/**/*.py"]

[tool.ruff.lint]
select = ["E", "W", "F", "I", "N", "B", "UP", "SIM", "RUF", "TC"]
```

Coverage: the Python files of `src/`, `tests/` and `examples/`, listed in `include`. Nothing else in the repository is checked: not the installed BMad tooling (`_bmad/`, `.agents/`, `.claude/`), which is third-party code the build never edits, and not the Python code blocks in Markdown files, which Ruff's default `include` would format. It finds style and lint findings of the selected rules. It cannot see types, imports between modules, or behaviour.

### 10.3 Pyright (10.2)

```toml
[tool.pyright]
include = ["src", "tests", "examples"]
pythonVersion = "3.14"
typeCheckingMode = "strict"
reportPrivateUsage = "error"
venvPath = "."
venv = ".venv"
executionEnvironments = [
    { root = "tests", reportPrivateUsage = "none", reportPrivateImportUsage = "none" },
    { root = "src" },
    { root = "examples" },
]
```

Coverage: the three folders. It finds type errors and private-name use in production code and in `examples/`; inside `tests/` private use is allowed (PY-4.3). It cannot see dynamic imports, or a public name imported from a private module, such as `from yapypl._stage import Producer`. Pyright runs on Node.js; the `nodejs` extra installs Node from the `nodejs-wheel-binaries` package, so no separate Node install is needed (11.7).

### 10.4 import-linter (10.3, 10.4)

```toml
[tool.importlinter]
root_packages = ["yapypl", "tests"]
exclude_type_checking_imports = false

[[tool.importlinter.contracts]]
name = "[AD-3, PY-2.6] yapypl layers: _pipeline and _errors > _stage > _tracing | _handler > _core; a lower layer must not import a higher one, and _tracing and _handler must not import each other"
type = "layers"
containers = ["yapypl"]
layers = ["_pipeline : _errors", "_stage", "_tracing | _handler", "_core"]

[[tool.importlinter.contracts]]
name = "[PY-1.3, PY-2.7, AD-2] a private module is internal to its parent package; import the parent's published names, not its private files"
type = "private_modules"
ignore_imports = ["tests.** -> yapypl.**"]
unmatched_ignore_imports_alerting = "none"

[[tool.importlinter.contracts]]
name = "[PY-2.9] production code must not import tests; only tests depend on yapypl"
type = "forbidden"
source_modules = ["yapypl"]
forbidden_modules = ["tests"]
```

Coverage: the packages `yapypl` and `tests`, with static imports including those under `TYPE_CHECKING`. It cannot see `examples/` (not a package; that the examples use only the public API, Requirement 12.2, is checked in review), dynamic imports, or dependencies through a published format such as the span attribute keys or the W3C carrier (AD-10). The `ignore_imports` entry lets tests reach any module's internals (AD-5, PY-4.2).

### 10.5 pytest (10.5)

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
filterwarnings = ["error"]
timeout = 60
```

AnyIO's pytest plugin comes with `anyio`. `tests/conftest.py` defines the `anyio_backend` fixture as `"asyncio"` (3.1). `filterwarnings = ["error"]` turns warnings into failures, for example for a stream that was never closed. Deadlines work at two levels, like a Go context: a test that checks that something finishes sets its own deadline with `anyio.fail_after`, so its failure names what did not finish; and `timeout = 60` (`pytest-timeout`) fails any test that runs longer than a minute, so a test without its own deadline cannot hang a run. A handler's worker thread cannot be stopped from outside; it ends with the test process. Coverage: the behaviour of Requirements 1–7 and 14 (9.3). Examples are not run by the tests; each example's task runs it.

Requirement 13 has no automated check; review checks it (13.9).

### 10.6 Entry points (Requirement 11)

`README.md` documents this set. Every command runs on `uv.lock` with `--locked`, which fails instead of changing a stale lock (11.4). uv takes the interpreter from `.python-version` (11.5).

| Operation | Command |
| --- | --- |
| Set up the environment | `uv sync --locked` |
| Run the tests | `uv run --locked pytest` |
| Check formatting | `uv run --locked ruff format --check` |
| Apply formatting | `uv run --locked ruff format` |
| Lint | `uv run --locked ruff check` |
| Type check | `uv run --locked pyright` |
| Check module boundaries | `uv run --locked lint-imports` |
| Run an example | `uv run --locked python examples/hello_world.py` (and the other two) |

The test command is Requirement 9.1's `uv run pytest`, plus the `--locked` assertion that 11.4 needs. The README's platform note is the Node.js note of §10.3. Updating dependencies (`uv lock --upgrade`) is a separate, deliberate change and is not part of this set (11.6).

`.github/workflows/checks.yml` runs `uv sync --locked` and the five check commands of this set on GitHub Actions, for every pull request and every push to `main`. Each action it uses is pinned to the commit of its release tag. A version of the library is a git tag `vX.Y.Z` on `main`, set by Yuri; another project depends on it through `[tool.uv.sources]` with that tag. No release is built (Yuri's decision, 2026-11-30).

## 11. Testing strategy (Requirement 9)

- **Fixtures** (`tests/conftest.py`):
  - `anyio_backend` returns `"asyncio"`;
  - `span_exporter` builds an SDK `TracerProvider` with a `SimpleSpanProcessor(InMemorySpanExporter())` and returns both. Tests pass the provider to `Pipeline(..., tracer_provider=...)` and never set the global provider (9.2).
- **Stubs** (`tests/stubs.py`): one small `Message` dataclass, and handlers for every role:
  - list feeder, upper-case processor, word splitter, list collector;
  - for each role, a variant that raises on a chosen call;
  - a feeder that blocks on a `threading.Event`, for cancellation tests.
  
  No network access (9.4). A test module may import the stubs with a relative import, such as `from ..stubs import ...` in `tests/_stage/`; Pyright resolves it. The absolute `tests.stubs` does not resolve, because Pyright's execution environment for `tests` (§10.3) has `tests/` as its root. A later task adds to `tests/stubs.py` the stubs its tests need.
- **Stage harness** (`tests/_stage/harness.py`): the test code that the stage tests and the pipeline tests share. It builds a stage with its streams, run control and tracer, feeds and receives envelopes, waits for a condition, and reads spans. The tests of the processor, feeder, splitter and collector stages import it relatively (`from .harness import ...`); `tests/test_pipeline.py` and `tests/test_tracing_config.py` import its general helpers (`from ._stage.harness import ...`). A later task adds to it what its tests share (Yuri's decision, 2026-11-30).
- **Names first, literals when needed** (13.7): tests use the owners' names where they can, such as expected span names from `outer_span_name`. The test of an owner (`outer_span_name`, `call_span_name`, `SpanAttribute`, `HandlerRole`, `HandlerMethod`, the templates and the message formats) writes out the values it checks, because it has no other way to catch a wrong value.
- **Coverage map** (9.3):

| File | Covers |
| --- | --- |
| `tests/test_api.py` | 8.6, 8.7: the set of public names of `yapypl` equals the nine published objects' names |
| `tests/test_pipeline.py` | 1.1–1.10, 3.1–3.9, 4.1–4.6: build rules, results, order, failure in each role, cancellation, a single `PipelineRunError` with `__cause__` |
| `tests/test_tracing_config.py` | 7.1–7.6: tracer name and version, global provider at run start, run with no SDK configured, no change to the global propagator |
| `tests/_handler/test_handler.py` | 2.1–2.10 |
| `tests/_stage/test_producer_consumer.py` | 3.5, 3.6, 3.7: send waits for the receiver, order is kept, closing the producer ends the consumer's iteration |
| `tests/_stage/test_feeder.py` | 6.1, 6.2, 6.8, 6.11, 6.13, 5.1, 5.2 |
| `tests/_stage/test_processor.py` | 6.3, 6.5, 6.6, 6.9, 6.10, 6.12 |
| `tests/_stage/test_splitter.py` | 6.4, 6.7, and interleaved outer spans share no parent (6.5) |
| `tests/_stage/test_collector.py` | 3.8, 5.3, 4.1 for `finish()` |
| `tests/_tracing/test_spans.py` | the W3C carrier round trip, root contexts, call span attributes |
| `tests/_tracing/test_format.py` | 14.1–14.9 |
| `tests/_core/test_formats.py` | 13.4, 13.5: the common format, the four kinds, log line quoting |

Four criteria are checked by review, not by a test (audit of task 11.5, Yuri's decision, 2026-11-30):
- 2.9, the library reads no attribute of a message. The privacy tests of 7.4 catch message content that reaches a span.
- 7.5, the documentation states that exception messages written by handlers reach the trace: a check of text, not of behaviour.
- 7.6 and 14.9, the library configures no tracer provider, exporter or propagator and sends nothing by itself: a test cannot prove that something is absent. Review checks that `src/` holds no such code.

## 12. Examples (Requirement 12)

Each example is a script that runs from the repository root. Each:
- sets up an SDK `TracerProvider` with `SimpleSpanProcessor(ConsoleSpanExporter(formatter=format_span))`;
- registers it with `trace.set_tracer_provider` as the application's global provider (7.2);
- builds a `Pipeline` without `tracer_provider`;
- runs it with `anyio.run(pipeline.run)`.

`SimpleSpanProcessor` prints each span line as soon as the span ends. The examples import only from `yapypl`, `anyio`, `opentelemetry` and the standard library (12.2). From yapypl they import only its public names, as `from yapypl import ...`; they never import a private module such as `yapypl._stage`. No automated check covers this rule (§10.3, §10.4); review does.

| File | Pipeline | Prints |
| --- | --- | --- |
| `examples/hello_world.py` | `GreetingFeeder` (three greetings from a list) → `UpperProcessor` → `GreetingCollector` (list of strings) | the list |
| `examples/word_count.py` | `LineFeeder` (`examples/data/words.txt`) → `WordSplitter` → `WordNormalizer` (lower case, punctuation stripped with `str.strip(string.punctuation)`) → `WordCounter` (`collections.Counter`; empty words not counted) | the five most frequent words with counts |
| `examples/jsonl_to_csv.py` | `OrderFeeder` (`examples/data/orders.jsonl`, parsed with `json.loads(line, parse_float=Decimal)`) → `TotalProcessor` (one CSV row with `quantity × unit_price`; sets `example.order.id` on `trace.get_current_span()`) → `CsvCollector` (writes `orders.csv` in `tempfile.mkdtemp(prefix="yapypl-example-")` in `finish()`, returns the path) | the path |

Input files are read relative to the script (`Path(__file__).parent / "data"`) (12.5). The temporary directory of the third example is left in place so that the CSV can be opened after the run.

## 13. Documentation

`README.md` gets these sections:
- the status line "Tested on CPython 3.14; newer versions should work but are not tested" (8.3);
- **Development**: the command table of §10.6 and the platform note;
- **Checks**: what each check covers (10.8);
- **Tracing**: the trace shape, the attribute table, `format_span`, and the privacy note on exception messages (7.5);
- **Examples**: the three examples in learning order, one line each (12.6).

`docs/PROJECT_MAP.md` is updated to the layout of §3.3 in its own task.
