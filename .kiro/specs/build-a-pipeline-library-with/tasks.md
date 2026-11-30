# Tasks: yapypl, a pipeline library with built-in OpenTelemetry tracing

Build order for `requirements.md` and the approved `design.md`. Section numbers (§) refer to `design.md`.

## Execution rules

- Work through the tasks in order. Tick a box only after its verification has passed.
- Create files only at the places listed in design §3.3. A file or place that is not listed there needs Yuri's decision first.
- Dependencies change only in task 1.3 (`uv lock`). Every other command runs with `--locked` and must leave `uv.lock` unchanged (Requirement 11.4, 11.6).
- In each task with tests, write the tests first, run them and see them fail, then implement until they pass.
- Tests use the owners' names where they can and write a literal only where they have no other way, such as the test of an owner checking its values (Requirement 13.7, PY-4.5).
- Commit only when Yuri asks.
- After each task, report as `.kiro/steering/implementation-rules.md` "Required report" asks: the change, new owners or modules, the commands run and their results, problems outside the task, and open decisions.

**Standard verification (V)**: every command below passes, run from the repository root (AD-15, Requirement 10.9):

```text
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked pyright
uv run --locked lint-imports
uv run --locked pytest
```

Then a review of the changed code against Requirement 13: every meaningful string is named once by its owner (design §8.2), and every library message is built through `_core`'s formats (Requirement 13.9).

## Tasks

- [x] 1. Lay out the approved structure, tooling and entry points
  - [x] 1.1 Replace the skeleton package with the layout of design §3.3:
    - Delete `src/yapypl/pipeline.py` and the whole `src/yapypl/stage/` package (`__init__.py`, `stage.py`, `feeder_stage.py`, `processor_stage.py`, `splitter_stage.py`, `collector_stage.py`, `message.py`, `handler.py`, `producer.py`, `consumer.py`).
    - Create every `src/yapypl/` file of §3.3, each holding only a module docstring that states its responsibility from §3.1 and §3.3. Keep `src/yapypl/py.typed`.
    - Create `tests/__init__.py` and `tests/_core/__init__.py`, `tests/_handler/__init__.py`, `tests/_stage/__init__.py`, `tests/_tracing/__init__.py`, each with a docstring only.
    - _Requirements: 8.6, 8.7, 8.8, 10.7_
  - [x] 1.2 Update `docs/PROJECT_MAP.md` to design §3.3: the tree and one table row per place, including `src/yapypl/_core/`, `_handler/`, `_tracing/`, `_stage/`, `tests/stubs.py`, `tests/conftest.py`, `examples/data/` and `.kiro/steering/`.
    - _Requirements: 8.6_
  - [x] 1.3 Write `pyproject.toml` as design §10.1–§10.5 specify:
    - the classifier, the dependencies and the `dev` dependency group;
    - the `[tool.ruff]`, `[tool.pyright]`, `[tool.importlinter]` and `[tool.pytest.ini_options]` tables.
    
    This is the one deliberate dependency change (11.6): run `uv lock`, then `uv sync --locked`. Keep `.python-version` at `3.14` (D7) and the `[build-system]` table unchanged.
    - _Requirements: 8.1, 8.2, 8.4, 8.5, 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 11.3, 11.5_
  - [x] 1.4 Update `README.md`:
    - the line "Tested on CPython 3.14; newer versions should work but are not tested";
    - a **Development** section with the command table of design §10.6 and the Node.js platform note of §10.3;
    - a **Checks** section stating each check's coverage, as in §10.2–§10.5, and that Requirement 13 is checked in review.
    - _Requirements: 8.3, 10.8, 11.1, 11.2, 11.4, 11.6, 11.7_
  - [x] 1.5 Verify:
    - run `uv sync --locked`, then the first four commands of V; all must pass;
    - `uv run --locked lint-imports` must report all three contracts kept;
    - `git -C /Users/lissdx/dev/ai-engineering/yapypl status` must show only the files of 1.1–1.4.
    
    pytest is not run yet: no test exists, and pytest exits with code 5 when it collects no tests. It runs from task 2 on.
    - _Requirements: 10.9, 11.4_

- [x] 2. Message formats in `_core` (design §8.1)
  - [x] 2.1 Write `tests/_core/test_formats.py`:
    - `format_message` builds `[` + `LIBRARY_NAME` + `] ` + kind + ` ` + body for every `MessageKind`;
    - `error_message`, `warning_message`, `log_line` and `output_message` each use their kind;
    - `log_line` joins `key=value` fields with single spaces and writes each value as design §8.1 says, including values with a line break and an escape character;
    - `quoted` wraps a name in single quotes.
  - [x] 2.2 Implement `src/yapypl/_core/_formats.py` and publish its names from `src/yapypl/_core/__init__.py` (design §3.1).
  - [x] 2.3 Verify: V.
  - _Requirements: 9.1, 13.1, 13.2, 13.3, 13.4, 13.5, 13.7, 13.8, 13.9_

- [x] 3. Handler contracts in `_handler` (design §4.2)
  - [x] 3.1 Write `tests/_handler/test_handler.py`:
    - each base class's `role` is its `HandlerRole` member, and the constructor has no role parameter;
    - creating a handler without `name` or `description` raises `TypeError`;
    - `name` and `description` are read back;
    - the four bases are abstract in their methods.
  - [x] 3.2 Write `tests/stubs.py`: one frozen `Message` dataclass and stub handlers for every role, as design §11 lists:
    - a list feeder, an upper-case processor, a word splitter, a list collector;
    - a variant of each role that raises on a chosen call;
    - a feeder that blocks on a `threading.Event`.
  - [x] 3.3 Implement `src/yapypl/_handler/_handler.py` (`Message`, `HandlerRole`, `HandlerMethod`, `Handler`, the four generic bases) and publish its names from `src/yapypl/_handler/__init__.py`. The docstrings of the four bases say that a subclass with its own `__init__` calls `super().__init__(name=..., description=...)`.
  - [x] 3.4 Verify: V.
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 9.4_

- [x] 4. Span names, outer spans, carrier and call spans in `_tracing` (design §7.1–§7.5)
  - [x] 4.1 Write `tests/conftest.py`: the `anyio_backend` fixture returning `"asyncio"`, and a `span_exporter` fixture that builds an SDK `TracerProvider` with `SimpleSpanProcessor(InMemorySpanExporter())` and returns the provider and the exporter. It never sets the global provider.
  - [x] 4.2 Write `tests/_tracing/test_spans.py`:
    - `tracer_for` uses `LIBRARY_NAME` and the installed version;
    - `open_outer_span` starts a trace root with the name from `outer_span_name` and the attributes `PIPELINE_NAME` and `MESSAGE_INDEX`, even inside a current application span;
    - `carrier_of` writes W3C Trace Context, and `parent_context` turns it back into a context whose span id is the outer span's;
    - `end_outer_span` ends with `UNSET`, and with `exhausted=True` sets `FEEDER_EXHAUSTED`;
    - `fail_outer_span` ends with `ERROR` and the given description;
    - `run_in_call_span`:
      - names the span with `call_span_name` and parents it on the given context;
      - sets every attribute of `CallSpanInfo`, and leaves out `MESSAGE_INDEX` when it is `None`;
      - makes the span current inside `invoke`;
      - records an exception and sets `ERROR`, then re-raises;
      - calls `annotate` before the span ends;
    - `mark_splitter_parts` and `mark_feeder_exhausted` set their attributes;
    - the global propagator is unchanged afterwards.
  - [x] 4.3 Implement `src/yapypl/_tracing/_names.py` and `src/yapypl/_tracing/_spans.py`, and publish their names from `src/yapypl/_tracing/__init__.py`. `format_span` comes in task 11.
  - [x] 4.4 Verify: V.
  - _Requirements: 5.2, 5.3, 6.1, 6.2, 6.3, 6.5, 6.6, 6.7, 6.8, 6.9, 6.10, 6.11, 6.12, 7.1, 7.4, 7.5, 7.6, 9.2, 13.1, 13.3_

- [x] 5. Envelope, Producer and Consumer in `_stage` (design §6.2)
  - [x] 5.1 Write `tests/_stage/test_producer_consumer.py`:
    - `Producer.send` waits until the consumer takes the envelope (no buffer);
    - envelopes arrive in send order;
    - closing the producer ends the consumer's `async for`;
    - `Envelope.with_message` keeps the carrier and the message index.
  - [x] 5.2 Implement `src/yapypl/_stage/_envelope.py`, `_producer.py` and `_consumer.py`. Only `_producer.py` and `_consumer.py` use the AnyIO stream API.
  - [x] 5.3 Verify: V.
  - _Requirements: 3.2, 3.5, 3.6, 3.7, 6.3, 6.4_

- [x] 6. Run control, the Stage base and the processor stage (design §6.1, §6.4, §6.5, §8.3)
  - [x] 6.1 Write `tests/_stage/test_processor.py`, running a `ProcessorStage` between a test feeding side and a test receiving side:
    - each result is sent on with the input's carrier and message index;
    - the handler runs in a worker thread, not the event loop thread;
    - the call span's parent is the outer span from the carrier and never the current context, its attributes match 6.6, and it is current inside `handle()`;
    - the span covers only the handler call;
    - a raising handler leaves an `ERROR` call span with the exception, records the first `StageFailure` in `RunControl`, and cancels the scope;
    - a second failure is recorded on its own span and not in `RunControl`;
    - no handler call starts after the scope is cancelled;
    - the producer is closed after the last message.
  - [x] 6.2 Implement `src/yapypl/_stage/_control.py`:
    - `RunControl`;
    - `StageFailure`, whose `description` is built with `FAILURE_TEMPLATE`;
    - `CANCELLED_TEMPLATE`;
    - `stop_description`.
  - [x] 6.3 Implement `src/yapypl/_stage/_stage.py` (`Stage`, `_call`, the private `HandlerFailedError`) and `src/yapypl/_stage/_processor.py`. Publish `ProcessorStage`, `Producer`, `Consumer`, `Envelope`, `RunControl` and `StageFailure` from `src/yapypl/_stage/__init__.py`.
  - [x] 6.4 Verify: V.
  - _Requirements: 3.3, 3.4, 3.6, 3.7, 4.1, 4.3, 4.4, 6.5, 6.6, 6.9, 6.10, 6.12, 13.6_

- [x] 7. The feeder stage (design §6.3)
  - [x] 7.1 Move the code that `tests/_stage/test_processor.py` shares with the other stage tests to `tests/_stage/harness.py` (design §11): building a stage with its streams, run control and tracer, feeding and receiving, waiting, and reading spans. `test_processor.py` imports it from there, and its tests pass with their assertions unchanged.
  - [x] 7.2 Write `tests/_stage/test_feeder.py`, using the harness:
    - one outer span per step, each the root of its own trace, ended with `UNSET` before its message is sent, with its carrier attached to the envelope;
    - `produce()` runs in a worker thread inside the first step's call span;
    - every step's call span is a child of its step's outer span;
    - the exhausting step marks `FEEDER_EXHAUSTED` on its call span and its outer span and closes the producer;
    - a raising step ends its outer span with `ERROR` and the failure description;
    - a run cancelled during a blocking step ends that outer span with `ERROR` and the cancelled description, and the cancellation propagates;
    - no span covers the whole run.
  - [x] 7.3 Implement `src/yapypl/_stage/_feeder.py`, with its `END` sentinel and `mark_exhausted_step` helper in the same file (D3). Publish `FeederStage`.
  - [x] 7.4 Verify: V.
  - _Requirements: 2.5, 3.7, 5.1, 5.2, 6.1, 6.2, 6.5, 6.8, 6.11, 6.13_

- [x] 8. The splitter stage (design §6.4)
  - [x] 8.1 Write `tests/_stage/test_splitter.py`, using the harness of task 7.1:
    - parts are sent in the returned order, each with the input's carrier and message index;
    - zero parts sends nothing;
    - `yapypl.splitter.parts` equals the number of parts;
    - when parts of two feeder messages pass in turn, every call span's parent is the outer span of its own message, and the spans of one message are siblings;
    - no outer span is opened or ended by the split.
  - [x] 8.2 Implement `src/yapypl/_stage/_splitter.py` and publish `SplitterStage`.
  - [x] 8.3 Verify: V.
  - _Requirements: 2.7, 3.6, 6.4, 6.5, 6.7_

- [x] 9. The collector stage (design §6.4)
  - [x] 9.1 Write `tests/_stage/test_collector.py`, using the harness of task 7.1:
    - `handle()` runs for every message in order;
    - after the consumer ends, `finish()` runs once, in its own trace root, without `MESSAGE_INDEX`, and its result is kept;
    - `finish()` also runs with no messages;
    - `finish()` does not run when the scope was cancelled before it;
    - a raising `finish()` becomes a `StageFailure` with method `finish`.
  - [x] 9.2 Implement `src/yapypl/_stage/_collector.py` and publish `CollectorStage`.
  - [x] 9.3 Verify: V.
  - _Requirements: 2.8, 3.8, 3.9, 4.1, 5.3, 6.6_

- [x] 10. Errors, the pipeline and tracing configuration (design §5, §8.3, §9)
  - [x] 10.1 Write `tests/test_pipeline.py`:
    - every build rule of §5.1 raises `PipelineBuildError` with its `BuildErrorText`;
    - a pipeline of only a feeder and a collector runs;
    - chained `add_*` calls return the same object;
    - `run()` returns `finish()`'s value, and messages keep their order through processors and splitters;
    - a handler failure in each role makes `run()` raise one `PipelineRunError` whose message is the failure description and whose `__cause__` is the handler's exception, with no exception group;
    - running threads finish before `run()` raises;
    - external cancellation propagates unchanged;
    - a second `run()` raises `PipelineBuildError`;
    - an incomplete pipeline can still be completed and run.
  - [x] 10.2 Write `tests/test_tracing_config.py`:
    - without `tracer_provider`, the global provider at `run()` time is used;
    - with no SDK provider set, a run behaves the same and records nothing;
    - after a run, the global tracer provider and the global propagator are unchanged;
    - no span or attribute holds a message, its `repr`, a return value or the result.
  - [x] 10.3 Implement:
    - `src/yapypl/_errors.py`: both classes derive from `Exception`; the `PipelineRunError` docstring says that exception messages written by handlers reach the trace;
    - `src/yapypl/_pipeline.py`: `Pipeline` and `BuildErrorText`;
    - in `src/yapypl/__init__.py`: re-export of `Pipeline`, `Message`, the four handler bases and the two errors (design §4.1).
  - [x] 10.4 Verify: V.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 1.10, 3.1, 3.2, 3.8, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 7.2, 7.3, 7.4, 7.5, 7.6, 13.6_

- [x] 11. Readable span lines and the full public API (design §4.1, §7.7)
  - [x] 11.1 Write `tests/_tracing/test_format.py` with spans from the `span_exporter` fixture:
    - call span lines show `role`, `handler`, `stage`, `message` and `duration_ms` with three decimals; the line of `finish()` has no `message`;
    - outer span lines show `pipeline`, `message` and `duration_ms`;
    - an application span shows `span` and `duration_ms`;
    - `status=ERROR` appears only on `ERROR` spans;
    - an application attribute such as `example.order.id` is never shown;
    - every line is a `log_line` ending with `os.linesep`;
    - `ConsoleSpanExporter(formatter=format_span)` accepts it.
  - [x] 11.2 Write `tests/test_api.py`: the public names of `yapypl` (names without a leading underscore) are exactly the `__name__`s of the nine objects of design §4.1, taken from their private modules. Then remove the list `PUBLISHED` and its test from `tests/test_pipeline.py`: `tests/test_api.py` is the one owner of the public names.
  - [x] 11.3 Implement `src/yapypl/_tracing/_format.py` with `LineField`, `DURATION_FORMAT` and `format_span` (`ReadableSpan` imported only under `TYPE_CHECKING`, D5). Publish it from `src/yapypl/_tracing/__init__.py` and re-export it from `src/yapypl/__init__.py`.
  - [x] 11.4 In `tests/_stage/harness.py` and `tests/_stage/test_producer_consumer.py`, replace `BUFFER_SIZE = 0` with `_NO_BUFFER` of `yapypl._pipeline`, the production owner of "no buffer" (PY-4.5).
  - [x] 11.5 Verify: V, then check that every acceptance criterion of Requirements 1–7 and 14 is covered by at least one test, using the coverage map of design §11; list any gap in the report.
  - _Requirements: 8.6, 8.7, 8.8, 9.3, 14.1, 14.2, 14.3, 14.4, 14.5, 14.6, 14.7, 14.8, 14.9_

- [x] 12. Examples (design §12)
  - [x] 12.1 Write `examples/hello_world.py`.
    Verify: `uv run --locked python examples/hello_world.py` prints the three upper-case greetings and one `format_span` line per span, and exits with code 0.
  - [x] 12.2 Write `examples/data/words.txt` (a short paragraph of original text with repeated words and punctuation) and `examples/word_count.py`.
    Verify: `uv run --locked python examples/word_count.py` prints the five most frequent words with their counts and the span lines, and exits with code 0.
  - [x] 12.3 Write `examples/data/orders.jsonl` (five orders with `id`, `item`, `quantity` and `unit_price`) and `examples/jsonl_to_csv.py`.
    Verify: `uv run --locked python examples/jsonl_to_csv.py` prints the path of a CSV with five rows and their totals, prints the span lines, and exits with code 0. No span line shows `example.order.id`.
  - [x] 12.4 Verify: V. Ruff and Pyright now cover `examples/`, with `reportPrivateUsage = error`. Then review that every example imports yapypl only as `from yapypl import ...` and never a private module (design §12): no check covers this rule.
  - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5_

- [ ] 13. Documentation for tracing and examples (design §13)
  - [ ] 13.1 Add a **Tracing** section to `README.md`:
    - one trace per feeder message;
    - the outer span and the call spans, and the root trace of `finish()`;
    - the attribute table of design §7.2;
    - how to plug in `format_span`;
    - the note that exception messages written by handlers reach the trace.
  - [ ] 13.2 Add an **Examples** section to `README.md` listing the three examples in learning order, each with its run command and one line on what it adds to the previous one.
  - [ ] 13.3 Verify:
    - V;
    - the three example commands of task 12 still exit with code 0;
    - every README command of design §10.6 runs as documented.
  - _Requirements: 7.5, 11.1, 12.6_
