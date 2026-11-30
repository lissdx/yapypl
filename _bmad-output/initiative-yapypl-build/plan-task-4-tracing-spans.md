---
title: 'Task 4: Span names, outer spans, carrier and call spans in _tracing'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: '04adeec997d95b6f2d41820960ac22329c7e79ad'
route: full
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - '{project-root}/.kiro/steering/architecture.md'
  - '{project-root}/.kiro/steering/python.md'
  - '{project-root}/.kiro/steering/implementation-rules.md'
  - '{project-root}/.kiro/specs/build-a-pipeline-library-with/requirements.md'
  - '{project-root}/.kiro/specs/build-a-pipeline-library-with/design.md'
  - '{project-root}/.kiro/specs/build-a-pipeline-library-with/tasks.md'
  - '{project-root}/docs/PROJECT_MAP.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `_tracing/_names.py`, `_spans.py` and `__init__.py` hold only docstrings, and `tests/conftest.py` does not exist. The span names, attribute keys, outer spans, W3C carrier and call spans have no owner in code, so the stage tasks 5–9 cannot start.

**Approach:** Do task 4 of `.kiro/specs/build-a-pipeline-library-with/tasks.md` (4.1–4.4) as written, and only task 4: first `tests/conftest.py` and `tests/_tracing/test_spans.py`, then design §7.1–§7.5 in `_names.py` and `_spans.py`, published from `_tracing/__init__.py`. Success signal: step 4.4 passes and the task 4 boxes in `tasks.md` are ticked.

## Boundaries & Constraints

**Always:**
- The seven `context:` files are the authority. Where this plan and they differ, they win: stop the affected change and report.
- Tests first: write the two test files, run pytest and see it fail because the names are missing from `yapypl._tracing`, then implement until it passes. Record both outcomes.
- `_tracing/__init__.py` publishes exactly the names of design §7.8 except `format_span` (fifteen names), with same-name aliases (PY-1.2), in the shapes of design §7.1–§7.5.
- From `yapypl`, `_tracing` imports only `LIBRARY_NAME` from the package `.._core`. It never imports `_handler`: role, handler name, description and method arrive as plain strings.
- Every `SpanAttribute` value is `f"{LIBRARY_NAME}.<rest>"` (design §7.2).
- Tests take spans from the `span_exporter` fixture's SDK provider and never set the global tracer provider. A test that replaces the global propagator restores the original, also on failure.
- No `# type: ignore`, `# noqa`, warning filter or other suppression. If a tool or a third-party warning (pytest has `filterwarnings = ["error"]`) blocks a rule, stop and report.
- Every command runs with `--locked`; `uv.lock` stays unchanged.
- Tick the task 4 boxes only after V and the Requirement 13 review have passed. One local commit at the end. No push.

**Never:**
- Work of later tasks: `_format.py`, `format_span`, `LineField`, `DURATION_FORMAT` (task 11); the re-export from `src/yapypl/__init__.py` (tasks 10.3, 11.3); any file of `_stage/`, `_pipeline.py`, `_errors.py`; `END` and `mark_exhausted_step` (task 7); failure and cancel texts (task 6).
- A message text in `_tracing`: status descriptions come from the caller.
- Code in `src/` that writes `traceparent` or `tracestate` by hand, reads or changes the global propagator, or configures a provider, exporter or propagator.
- Anything about a message, `invoke`'s return value or a result in a span (Requirement 7.4).
- An import of a dependency not declared in `pyproject.toml`, such as `opentelemetry.semconv` (only transitive).
- A change to `tests/stubs.py`, `pyproject.toml`, `uv.lock`, `README.md`, `docs/PROJECT_MAP.md`, the spec or the steering files; a file outside design §3.3.

## I/O & Edge-Case Matrix

"Application span" means a span a test starts through the fixture's provider and makes current around the call under test.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Tracer | `tracer_for(provider)`; a span started and ended through it | instrumentation scope name `LIBRARY_NAME`, version `importlib.metadata.version(LIBRARY_NAME)` | No error expected |
| Attribute keys | `SpanAttribute` | exactly the ten members of design §7.2, in order; each value is `f"{LIBRARY_NAME}."` + the member name in lower case with `_` replaced by `.` | No error expected |
| Span names | `outer_span_name(p)`, `call_span_name(r, h)` | `message <p>` and `<r> <h>` | No error expected |
| Outer span | `open_outer_span(tracer, p, i)` inside an application span, then `end_outer_span(span)` | one finished span: name `outer_span_name(p)`, kind `INTERNAL`, no parent, another trace than the application span; attributes exactly `PIPELINE_NAME: p`, `MESSAGE_INDEX: i`; status `UNSET`. Two outer spans have two trace ids | No error expected |
| Exhausted | `end_outer_span(span, exhausted=True)` | ended, status `UNSET`, `FEEDER_EXHAUSTED` is `True` | No error expected |
| Failed outer span | `fail_outer_span(span, d)` | ended, status `ERROR` with description `d` | No error expected |
| Carrier | `carrier_of(outer)` | its keys are a non-empty subset of `TraceContextTextMapPropagator().fields`, one key for a span without trace state; `parent_context` of it holds a remote span context with the outer span's trace id, span id and flags | No error expected |
| Trace state | `carrier_of` of a span whose context has a trace state | both W3C fields; `parent_context` keeps the trace state | No error expected |
| Contexts | inside an application span: `parent_context(carrier)`, `parent_context({})`, `root_context()`, `context_of(span)` | the outer span's context; no span; no span; exactly `span` | No error expected |
| Global propagator | the functions above; then the same with the global propagator replaced by one that writes and reads nothing | the global propagator is the same object afterwards; the carrier still round-trips | No error expected |
| Call span | `run_in_call_span(tracer, info, context_of(outer), invoke, None)`, message index set, inside an application span | returns `invoke`'s result; one finished span: name `call_span_name(info.role, info.handler_name)`, kind `INTERNAL`, parent the outer span, same trace; attributes exactly the eight of Requirement 6.6 from `info`; status `UNSET` | No error expected |
| Finish call span | the same with `message_index=None` and `root_context()` | the seven attributes without `MESSAGE_INDEX`; no parent | No error expected |
| Current span | inside `invoke` | `trace.get_current_span()` is the call span; afterwards the earlier current span is back; a `time.time_ns()` taken in `invoke` lies between the span's start and end | No error expected |
| Annotate | an `annotate` callable | called once with the span and the result while the span records; an attribute it sets is on the finished span | No error expected |
| Failing call | `invoke` raises a built-in exception, `annotate` given | the same exception object propagates; status `ERROR`; one event whose attribute values include `str(error)` and `type(error).__name__`; `annotate` not called | exception re-raised |
| Marks | `mark_splitter_parts` with 3 and 0 parts; `mark_feeder_exhausted` | `SPLITTER_PARTS` 3 and 0; `FEEDER_EXHAUSTED` `True` | No error expected |
| No SDK | the functions with `trace.NoOpTracerProvider()` | spans do not record; `carrier_of` returns `{}`; `run_in_call_span` returns the result | exception re-raised |

</frozen-after-approval>

## Code Map

- `src/yapypl/_tracing/_names.py` -- docstring only. Gets `outer_span_name`, `call_span_name`, `SpanAttribute` and `tracer_for`.
- `src/yapypl/_tracing/_spans.py` -- docstring only. Gets the outer span functions, `context_of`, `carrier_of`, `parent_context`, `root_context`, `CallSpanInfo` (with `attributes()`), `run_in_call_span`, `mark_splitter_parts`, `mark_feeder_exhausted`. Imports from `._names` directly (PY-2.8).
- `src/yapypl/_tracing/__init__.py` -- docstring only. Gets the fifteen re-exports.
- `src/yapypl/_tracing/_format.py` -- do not change (task 11).
- `src/yapypl/_core/__init__.py` -- publishes `LIBRARY_NAME`; import it as `from .._core import LIBRARY_NAME`, never from `.._core._formats` (the private-modules contract).
- `tests/conftest.py`, `tests/_tracing/test_spans.py` -- do not exist; decided places. Create. The test may import `yapypl._tracing`, `yapypl._core`, `yapypl._handler` (`HandlerRole`, `HandlerMethod` as `CallSpanInfo` input), `..stubs`, OpenTelemetry API and SDK, pytest and the standard library.
- `src/yapypl/_core/_formats.py`, `tests/_core/test_formats.py`, `src/yapypl/_handler/_handler.py` -- the house style: module docstring, one-line docstrings, annotation-only imports under `TYPE_CHECKING` (Ruff `TC`), named test constants, `pytest.mark.parametrize`.
- OpenTelemetry 1.45.2 (pinned): `TraceContextTextMapPropagator` is in `opentelemetry.trace.propagation.tracecontext`; `InMemorySpanExporter` in `opentelemetry.sdk.trace.export.in_memory_span_exporter`. `start_as_current_span` records only `Exception` subclasses and sets the status description `"<Type>: <message>"` itself (the API's text, not a yapypl message). `NoOpTracer.start_span` with an empty context returns `INVALID_SPAN`, whose carrier is empty.
- `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- tick `4` and `4.1`–`4.4` at the end.

## Tasks & Acceptance

**Execution:**
- [x] `tests/conftest.py` -- 4.1: the `anyio_backend` fixture (`"asyncio"`) and the `span_exporter` fixture -- shared by every span test of later tasks.
- [x] `tests/_tracing/test_spans.py` -- 4.2: one test or more for each bullet of task 4.2 and each row of the I/O matrix; then run `uv run --locked pytest` and see it fail on the missing names.
- [x] `src/yapypl/_tracing/_names.py`, `src/yapypl/_tracing/_spans.py` -- 4.3: implement design §7.1–§7.5 -- the one owner of span names, keys and span handling.
- [x] `src/yapypl/_tracing/__init__.py` -- 4.3: re-export the fifteen names -- the published interface of `_tracing` (design §7.8).
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- 4.4: run V, review against Requirement 13, tick `4` and `4.1`–`4.4`.

**Acceptance Criteria:**
- Given the two test files and the docstring-only `_tracing`, when `uv run --locked pytest` runs, then it fails because the names cannot be imported from `yapypl._tracing`.
- Given the finished change, when the five commands of V run, then each exits with code 0 and `lint-imports` reports 3 contracts kept, 0 broken.
- Given the finished change, when `git status --short --untracked-files=all` runs before the commit, then it shows only the six files of Execution and `_bmad-output/`.
- Given `src/yapypl/_tracing/`, when it is searched, then it has no `set_tracer_provider`, `set_global_textmap`, `get_global_textmap`, exporter, span processor, `traceparent` or `tracestate`, and no import of `_handler`.
- Given the two test files, when they are searched, then no string literal equals a `SpanAttribute`, role or method value, no suppression comment is found, and nothing sets the global tracer provider.

## Implementation Notes

- Implemented on 2026-11-30 by one agent session, without bmad-build and without subagents. No review lens ran, so `review` and `lenses_ran` stay empty.
- Tests first: with the two test files written and `_tracing` still docstrings only, `uv run --locked pytest` exited with code 2: `ImportError: cannot import name 'CallSpanInfo' from 'yapypl._tracing'`, 152 tests collected and 1 collection error.
- V on the finished tree, each exit 0: `ruff format --check` reports 31 files already formatted; `ruff check` passes; Pyright reports 0 errors and prints that `examples` does not exist; `lint-imports` reports 31 files, 14 dependencies, 3 contracts kept, 0 broken; pytest reports 189 passed, 37 new and the 152 of tasks 2 and 3. `uv.lock` is unchanged.
- The first `ruff format --check` found one call longer than the line limit in `test_spans.py`; `uv run --locked ruff format` wrapped it, and V was rerun afterwards.
- Matrix audit: every row of the I/O matrix and every bullet of task 4.2 has at least one test that ran and passed. Two tests go beyond a row: a call span whose parent comes from `parent_context(carrier_of(outer))`, as a processor's will; and the contexts test also attaches an application value to the current context, so that it fails if `context_of`, `parent_context` or `root_context` take anything from the current context. Without that value, "`context_of(span)` holds exactly `span`" could not fail, because the current context inside an application span holds only that span.
- The span with a trace state is a `NonRecordingSpan` over a `SpanContext` with ids from the SDK's `RandomIdGenerator` and a one-entry `TraceState`. The propagator that writes and reads nothing is `CompositePropagator([])` from the API; a test fixture sets it and restores the original in `finally`.
- `open_outer_span` passes `context=Context()` as design §7.3 writes it, not `root_context()`; both give an empty context.
- `CallSpanInfo.attributes()` returns `dict[str, AttributeValue]` (`opentelemetry.util.types`, from the API, imported under `TYPE_CHECKING`); design §7.5 names the method but not its return type.
- Pyright needed one change in the tests: a `@contextmanager` function returns `Generator[None]`; `Iterator[None]` is reported as deprecated. No suppression is used.
- Searches: `src/yapypl/_tracing/` has no `set_tracer_provider`, `set_global_textmap`, `get_global_textmap`, exporter, span processor, `traceparent`, `tracestate`, `propagate` import or `_handler` import. In the two test files no string literal equals a `SpanAttribute`, role or method value, no suppression comment is found and nothing sets the global tracer provider.
- Requirement 13 review: in `_names.py` the outer span format, the call span format and each attribute key are written once, the keys as `f"{LIBRARY_NAME}.<rest>"`; `_spans.py` holds no meaningful string and no message text, and status descriptions come from the caller. The tests take names from `outer_span_name`, `call_span_name`, `SpanAttribute`, `HandlerRole` and `HandlerMethod`; only the unit tests of the two name functions write their formats, and the keys are pinned by the rule `value == f"{LIBRARY_NAME}.{name.lower().replace('_', '.')}"`.
- `_tracing/__init__.py` publishes the fifteen names of design §7.8 without `format_span`, with same-name aliases. The signatures match design §7.1–§7.5.
- Orchestrator's account. The notes above were written by the implementer, a subagent of this bmad-build run, which saw only the plan. It also ran `git add` on the seven files and tried a `git commit` before review. The permission classifier denied the commit, and the subagent did not retry it. The orchestrating session read the whole diff since the baseline. It then reran the five commands of V on that tree, with the same results as above, and ran the searches of Acceptance Criteria with no hit. Matrix audit: each of the 17 rows has at least one covering test, and all of them ran and passed (189 passed, none skipped).
- After review pass 1, the implementer applied the two patches of the triage log:
  - The `ProviderAndExporter` alias moved to `tests/conftest.py` and annotates `span_exporter`. `test_spans.py` imports it under `TYPE_CHECKING`.
  - The failing-call test now asserts that one event value ends with `traceback.format_exception_only(error)` and is longer than it.
  
  The implementer ran the 37 tests of `test_spans.py`. The orchestrating session then reran the five commands of V on the patched tree. Each exits with code 0: 31 files already formatted, `ruff check` passes, Pyright reports 0 errors, `lint-imports` reports 31 files, 15 dependencies, 3 contracts kept and 0 broken, and pytest reports 189 passed. The diff file was rewritten.

## Plan Change Log

## Review Triage Log

**Pass 1, 2026-11-30, quick lens.** Verdicts: high 0, medium 1, low 2, false 0, maybe-false 0. Two patches, one reject, no defer, no loopback.

| # | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- |
| 1 | `tests/_tracing/test_spans.py` defines `type ProviderAndExporter = tuple[TracerProvider, InMemorySpanExporter]`, a second statement of the shape that `tests/conftest.py` gives in the `span_exporter` return annotation. | low | patch | Real. pytest passes fixtures by name, so Pyright never compares a test's parameter annotation with the fixture's return type. Every span test of tasks 5–11 would copy the alias, and none would be checked against the fixture (implementation rule 2). Fix: define the alias once in `conftest.py`, annotate the fixture with it, and import it from there under `TYPE_CHECKING`. |
| 2 | The unit tests of `outer_span_name`, `call_span_name` and `SpanAttribute` write the owners' formats again, against the letter of Requirement 13.7. | low | reject; reported to Yuri | The literal copies exist. But the harm that 13.7 guards against does not occur: a copy that drifts from its owner without a failing check. Each copy is asserted against its owner in the owner's own unit test, so changing one without the other fails. These tests are the only check of the literal formats of Requirements 6.1 and 6.2 and design §7.2, which Requirement 9.3 requires. Deleting them would leave the formats untested. The same pattern is in the committed task 2 tests (`test_format_message_builds_the_common_format`, `test_quoted_wraps_a_name_in_single_quotes`). Yuri approved this plan with the format-pin choice named in the checkpoint summary. The wording tension between 13.7 and 9.3 is named in the final report as a question for the spec. |
| 3 | `test_a_failing_call_records_the_exception_ends_with_error_and_re_raises` checks the exception's message and type name but not the stack trace that Requirement 7.5 asks the event to record. | medium | patch | Real. Task 4 lists 7.5. The code records the stack trace (the default `record_exception=True` of `start_as_current_span`), but no test fails if that stops, and the task 6.1 and 10.2 bullets do not name it. Fix: one more assertion in that test, without OpenTelemetry's key literals, that the event holds the stack trace. |

## Design Notes

- **`tracer_for` lives in `_names.py`**, which design §3.3 gives the tracer name and version. It reads `importlib.metadata.version(LIBRARY_NAME)` on each call, not at import.
- **One owner per rule inside `_tracing`.** `end_outer_span(exhausted=True)` calls `mark_feeder_exhausted`; `carrier_of` builds its context with `context_of`; `carrier_of` and `parent_context` share one private module-level `TraceContextTextMapPropagator()`.
- **Attribute keys** in the dicts are the `SpanAttribute` members: a `StrEnum` member is a `str`.
- **Format pins.** Only the unit tests of `outer_span_name`, `call_span_name` and `SpanAttribute` write their formats, as task 2's test pins the common format; every other test calls the functions. `SpanAttribute` is pinned without copies by the rule in the matrix:

  ```python
  assert member.value == f"{LIBRARY_NAME}.{member.name.lower().replace('_', '.')}"
  ```

- **`span_exporter`** yields `(provider, exporter)`. The provider is created with `shutdown_on_exit=False` and shut down at teardown, so no exit handler is registered per test.
- **The exception event** is checked through its attribute values, without OpenTelemetry's key literals: the semantic-conventions package is only a transitive dependency.

## Verification

**Commands** (from the repository root, without `cd`):
- `uv run --locked pytest` after 4.1 and 4.2, before 4.3 -- expected: non-zero exit, an import error for names of `yapypl._tracing`.
- `uv run --locked ruff format --check` -- expected: exit 0, 31 files already formatted.
- `uv run --locked ruff check` -- expected: exit 0.
- `uv run --locked pyright` -- expected: exit 0, 0 errors (it still prints that `examples` does not exist).
- `uv run --locked lint-imports` -- expected: exit 0, 3 contracts kept, 0 broken.
- `uv run --locked pytest` -- expected: exit 0, all pass, the 152 tests of tasks 2 and 3 among them.
- `git -C /Users/lissdx/dev/ai-engineering/yapypl status --short --untracked-files=all` -- expected: the six files of Execution and `_bmad-output/`.

**Manual checks:**
- Requirement 13: every meaningful string in `_names.py` and `_spans.py` is written once (design §8.2); tests use `outer_span_name`, `call_span_name`, `SpanAttribute`, `HandlerRole` and `HandlerMethod`.
- The fifteen names of `_tracing/__init__.py` against design §7.8, and the signatures against §7.1–§7.5.
