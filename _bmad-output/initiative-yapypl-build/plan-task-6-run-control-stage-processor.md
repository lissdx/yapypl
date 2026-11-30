---
title: 'Task 6: Run control, the Stage base and the processor stage'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: '284fe432b6bfc66f607224d3ebb24e1d2f83de0f'
route: full
route_source: auto
risk: medium
review: thorough
review_source: pinned
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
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

**Problem:** `_stage/_control.py`, `_stage.py` and `_processor.py` hold only docstrings, and `_stage/__init__.py` publishes nothing. No code calls a handler, records a failure or stops a run, so the stages of tasks 7–9 and the pipeline run of task 10 have no base.

**Approach:** Do task 6 of `.kiro/specs/build-a-pipeline-library-with/tasks.md` (6.1–6.4) as written, and only task 6: first the tests in `tests/_stage/test_processor.py`, then `RunControl` and `StageFailure` (design §6.5, §8.3), the `Stage` base with `_call` (§6.1) and `ProcessorStage` (§6.4), published from `_stage/__init__.py`. Success signal: step 6.4 (V) passes and the task 6 boxes in `tasks.md` are ticked.

## Boundaries & Constraints

**Always:**
- The seven `context:` files are the authority. Where this plan and they differ, they win: stop the affected change and report.
- Tests first: write the stubs and the tests, run pytest and see it fail on the missing names, then implement until it passes. Record both outcomes.
- The shapes of design §6.5 exactly: `StageFailure` is a `@dataclass(frozen=True, slots=True)` with `pipeline_name`, `stage_index`, `role`, `handler_name`, `method`, `cause` and the property `description`; `RunControl(pipeline_name)` has `bind(scope)`, `fail(failure)`, the property `failure` and `stop_description()`. No other public member.
- The private signal of a failed handler call is `HandlerFailedError`, a direct subclass of `Exception`, defined in `_stage.py` and raised without a message. Yuri's decision of 2026-11-30: Ruff's rule N818 rejects the design's name `HandlerFailed`. This change also renames it in the spec: its two mentions in design §6.1, its one in design §6.3 and its one in task 6.3 of `tasks.md`.
- `Stage._call(method, invoke, parent, message_index, annotate=None)` is the only code of `_stage` that runs a handler method. It does the four steps of design §6.1 in their order: the cancellation checkpoint, the `CallSpanInfo` with this stage's count of calls of `method`, the worker thread through `run_in_call_span` with `abandon_on_cancel` left at its default, and on an `Exception` the `StageFailure` in `RunControl` followed by `HandlerFailedError`.
- `Stage.run` returns normally after `HandlerFailedError`, lets a cancellation and every other exception propagate, and always closes the stage's producer and consumer in `finally`.
- The base serves tasks 7–10 without a change: a stage subclass gets its handler, the pipeline name, the tracer, the `RunControl` and `_call` as protected members; `FeederStage` has no consumer and `CollectorStage` no producer.
- The two texts are `FAILURE_TEMPLATE` and `CANCELLED_TEMPLATE` in `_control.py`, with the texts of design §8.3, built through `error_message` and `quoted`. The source holds no other meaningful string.
- Imports: another module through its package (`.._core`, `.._handler`, `.._tracing`); a file of `_stage` directly from the file that defines the name (PY-2.7, PY-2.8).
- `_stage/__init__.py` publishes exactly `ProcessorStage`, `Producer`, `Consumer`, `Envelope`, `RunControl` and `StageFailure`, each with a same-name alias.
- A stub handler that 6.1 needs and `tests/stubs.py` lacks is added to `tests/stubs.py`, as a subclass of an existing stub. Yuri's decision of 2026-11-30: this change also ends the Stubs item of design §11 with the sentence "A later task adds to `tests/stubs.py` the stubs its tests need.", so that the design matches the stubs file.
- A test that waits for something to finish sets its own deadline with `anyio.fail_after` (design §10.5).
- No `# type: ignore`, `# noqa`, warning filter or other suppression. Every command runs with `--locked`; `uv.lock` stays unchanged.
- Tick the task 6 boxes only after V and the Requirement 13 review have passed. One local commit at the end, made by the orchestrating session. No push.

**Never:**
- Work of later tasks: `FeederStage`, `END`, `mark_exhausted_step` (task 7); `SplitterStage` (task 8); `CollectorStage` (task 9); `_pipeline.py`, `_errors.py`, a stream or a task group created in production code, `src/yapypl/__init__.py` (task 10); `_format.py` (task 11).
- Publishing `Stage`, `HandlerFailedError` or the two templates from `_stage/__init__.py`.
- In `RunControl`: a lock, a timeout, a list of failures, a log line. In `Stage`: a retry, a catch of `BaseException`, `abandon_on_cancel=True`, a shield, or a reaction to a stream error.
- The text of an exception, a message, its `repr` or a handler's return value in a description, a span or an attribute (Requirement 7.4): the failure description does not repeat the cause's message.
- A change to `tests/conftest.py`, `_envelope.py`, `_producer.py`, `_consumer.py`, `pyproject.toml`, `uv.lock`, `README.md`, `docs/PROJECT_MAP.md` or the steering files; a change to `design.md` or `tasks.md` other than the rename, the sentence of design §11 and the task 6 ticks; a file outside design §3.3.

## I/O & Edge-Case Matrix

"The harness" is one `ProcessorStage` with stage index 1 between a test feeding `Producer` and a test receiving `Consumer`, over two streams with no buffer. Its `RunControl` is bound to the cancel scope that the stage runs in. Every envelope carries the carrier of a real outer span.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Results sent on | three envelopes of three outer spans are fed, then the feeding producer closes | three envelopes arrive in feed order; each holds the handler's result and its input's carrier object and message index; then the receiving loop ends, because the stage closed its producer | No error expected |
| Worker thread | one envelope; the handler records its thread | `handle()` ran in a thread that is not the event loop thread | No error expected |
| Call span | envelopes fed while an application span is current | one call span for each call: named by `call_span_name`, kind `INTERNAL`, a child of the outer span of its envelope's carrier and never of the application span; its attributes are those of 6.6, with `yapypl.call.index` 0, 1, 2 and the envelope's message index; inside `handle()` the current span is this call span | No error expected |
| Span covers only the call | the test notes the time while the stage waits to receive, feeds, notes the time again while the stage waits to send, then takes the result | first time ≤ span start ≤ span end ≤ second time | No error expected |
| One call at a time | the handler waits in its first call; the test offers a second envelope | the second send still waits and no second call has started; after the release both results arrive in order | No error expected |
| Handler raises | the handler raises in its second call | the first result arrives; the second call's span ends `ERROR` with the exception event (type, message, stack trace); `RunControl.failure` holds the pipeline name, stage index 1, the handler's role and name, the method `HANDLE` and the same exception object as cause; the bound scope is cancelled; nothing is sent for the second message; both of the stage's stream ends are closed | `stage.run()` returns without raising |
| Second failure | the test records a first failure in `RunControl` while the handler's call runs; then the handler raises | the call's span ends `ERROR` with its own exception; `RunControl.failure` is still the first failure | `stage.run()` returns without raising |
| Cancelled before a call | an envelope is handed to the waiting stage, and the scope is cancelled before the stage runs again | no handler call, no call span, nothing sent on; `RunControl.failure` is `None` | the cancellation ends `stage.run()` |
| Cancelled while a call runs | the scope is cancelled, without a failure, while the handler's call runs | `stage.run()` has not ended while the handler waits; after the release the call's span ends with status `UNSET` and nothing is sent on | the cancellation ends `stage.run()` |
| Failure description | a `StageFailure` of pipeline `chat`, stage 1, role `processor`, handler `upper`, method `HANDLE` | `[yapypl] ERROR pipeline 'chat': processor 'upper' (stage 1) failed in handle` | No error expected |
| Stop description | `RunControl("chat")` before a failure, and after two calls of `fail` | before: `[yapypl] ERROR pipeline 'chat': run cancelled`; after: the first failure's description | No error expected |
| Fail without a scope | `fail` on a `RunControl` that no scope was bound to | the failure is kept; nothing is cancelled | No error expected |

</frozen-after-approval>

## Code Map

- `src/yapypl/_stage/_control.py` -- docstring only. Gets `FAILURE_TEMPLATE`, `CANCELLED_TEMPLATE`, `StageFailure`, `RunControl`.
- `src/yapypl/_stage/_stage.py` -- docstring only. Gets `HandlerFailedError` and `Stage`.
- `src/yapypl/_stage/_processor.py` -- docstring only. Gets `ProcessorStage`.
- `src/yapypl/_stage/__init__.py` -- docstring only. Gets the six re-exports.
- `src/yapypl/_stage/_envelope.py`, `_producer.py`, `_consumer.py` -- task 5. Reuse `Envelope.with_message`, `Producer.send`/`close`, `Consumer` (`async for`, `close`). Both `close()` calls may be repeated. Do not change.
- `src/yapypl/_tracing/__init__.py` -- reuse `CallSpanInfo`, `run_in_call_span(tracer, info, parent, invoke, annotate)` and `parent_context(carrier)`. `run_in_call_span` already makes the span current, records the exception, sets `ERROR` and re-raises. Do not change.
- `src/yapypl/_handler/__init__.py` -- `Handler` (`role`, `name`, `description`), `HandlerMethod`, `ProcessorHandler`.
- `src/yapypl/_core/__init__.py` -- `error_message`, `quoted`.
- `tests/stubs.py` -- nine stubs. `BlockingFeeder` and `RELEASE_WAIT_SECONDS` are the model of a stub that waits. Add the two processor stubs of Design Notes; change nothing else.
- `tests/_stage/test_processor.py` -- does not exist; a decided place. Create.
- `tests/conftest.py` -- `anyio_backend`, `span_exporter`. Do not change.
- House style: `tests/_stage/test_producer_consumer.py` (stream fixture, named constants, a helper task class) and `tests/_tracing/test_spans.py` (span assertions through `SpanAttribute`, `call_span_name`, `CallSpanInfo`).
- `.kiro/specs/build-a-pipeline-library-with/design.md` -- two edits, nothing else:
  - `HandlerFailed` at line 277 (§6.1 step 4, twice) and line 311 (§6.3 step 4): rename to `HandlerFailedError`.
  - §11, the Stubs item: its last paragraph is line 699 and ends with "has `tests/` as its root." Append the sentence of Boundaries to that paragraph.
- `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- `HandlerFailed` at line 125 (task 6.3): rename. Tick `6` and `6.1`–`6.4` at the end.
- AnyIO 4.16.0 on asyncio, probed on 2026-11-30:
  - `anyio.lowlevel.checkpoint_if_cancelled()` raises the cancellation exception when the scope is cancelled; otherwise it returns without yielding.
  - `anyio.to_thread.run_sync(func, *args)` waits for the thread also when the scope is cancelled meanwhile. It returns the result or raises the function's exception; the cancellation then arrives at the next checkpoint, such as `Producer.send`.
  - `scope.cancel()` called by the stage's own task does not interrupt that task. A task group whose own scope was cancelled exits without an exception group.
  - A `Producer.send` to a stage that already waits to receive returns without yielding after the hand-off. So `await feeding.send(envelope)` followed by `scope.cancel()`, with no `await` between them, gives the state "cancelled before a call".
  - `anyio.wait_all_tasks_blocked()` also returns while a handler thread runs: it does not tell that a call has ended. To know that the stage waits to send, read `statistics().tasks_waiting_send` of the test's receive stream. To wait for a stub's `threading.Event`, use `anyio.to_thread.run_sync(event.wait, seconds)`.
  - Test code inside a task group whose scope the `RunControl` is bound to is cancelled by a failure too. Assert after the group, on objects created before it; Pyright reports names bound inside the group as possibly unbound.
- Tooling, probed on 2026-11-30: Pyright strict accepts `class Stage[HandlerT: Handler](ABC)`, `Stage[ProcessorHandler[Any, Any]]` and `await anyio.to_thread.run_sync(run_in_call_span, tracer, info, parent, invoke, annotate)` typed as `T`. Ruff B023 flags a lambda over the loop variable; `functools.partial(self._handler.handle, envelope.message)` passes. Pyright rejects a subclass attribute that narrows the type of a base attribute of the same name. Ruff N818 fails `class HandlerFailed(Exception)` and passes `class HandlerFailedError(Exception)`.

## Tasks & Acceptance

**Execution:**
- [x] `.kiro/specs/build-a-pipeline-library-with/design.md`, `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- rename the four mentions of `HandlerFailed` to `HandlerFailedError`, and end the Stubs item of design §11 with its new sentence -- the spec agrees with the code and the stubs file (Yuri's decisions).
- [x] `tests/stubs.py` -- 6.1: add the two processor stubs of Design Notes -- the tests need code inside `handle()` that records, and code that waits.
- [x] `tests/_stage/test_processor.py` -- 6.1: one test or more for each bullet of task 6.1 and each row of the I/O matrix; then run `uv run --locked pytest` and see it fail on the missing names.
- [x] `src/yapypl/_stage/_control.py` -- 6.2: the two templates, `StageFailure`, `RunControl` -- the single owner of the failure and cancel texts (design §6.5).
- [x] `src/yapypl/_stage/_stage.py`, `src/yapypl/_stage/_processor.py` -- 6.3: `HandlerFailedError`, `Stage` with `run` and `_call`, and `ProcessorStage` -- the one place that calls a handler, and the first stage loop.
- [x] `src/yapypl/_stage/__init__.py` -- 6.3: publish the six names.
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- 6.4: run V, review against Requirement 13, tick `6` and `6.1`–`6.4`.
- [x] `tests/_handler/test_handler.py`, `tests/_stage/test_producer_consumer.py` -- review pass 1: add the two new stubs to `STUBS`, and import `Producer`, `Consumer` and `Envelope` from `yapypl._stage` -- the earlier tests stay true after this change (triage rows 10 and 25).

**Acceptance Criteria:**
- Given the stubs, the test file and the docstring-only `_stage` files, when `uv run --locked pytest` runs, then it fails because a name of task 6 cannot be imported.
- Given the finished change, when the five commands of V run, then each exits with code 0, `lint-imports` reports 3 contracts kept and 0 broken, and pytest passes the 197 earlier tests too.
- Given `src/yapypl/_stage/`, when it is searched for `run_in_call_span` and `to_thread`, then only `_stage.py` matches.
- Given `src/yapypl/_stage/__init__.py`, when its imports are listed, then they are the six names of task 6.3 and nothing else.
- Given `.kiro/`, `src/` and `tests/`, when they are searched for `HandlerFailed`, then every match reads `HandlerFailedError`.
- Given the finished change, when `git diff` of `design.md` is read, then it shows only the rename on two lines and the new last sentence of the Stubs item of §11.
- Given the finished change, when `git status --short --untracked-files=all` runs before the commit, then it shows only the files of Execution and `_bmad-output/`.

## Implementation Notes

- Red run (after 6.1, before 6.2): `uv run --locked pytest` exited 2, collection error `ImportError: cannot import name 'Consumer' from 'yapypl._stage'`: `_stage/__init__.py` published none of the six names yet.
- Green run: `uv run --locked pytest` exited 0, 220 passed (197 earlier + 23 new; the frozen test runs once per field of `StageFailure`).
- V on the finished tree, each command with exit code 0:
  - `ruff format --check`: 33 files already formatted.
  - `ruff check`: passed.
  - Pyright: 0 errors; it prints that `examples` does not exist.
  - `lint-imports`: 33 files and 45 dependencies analysed, 3 contracts kept, 0 broken.
  - pytest: 220 passed.
- The harness runs the stage in a cancel scope of its own (`StageRun` in the test file) and binds the `RunControl` to that scope. A failure or a cancellation therefore stops the stage and not the test, which plays the two neighbouring stages and asserts after the run. The Code Map note on test code inside a bound task group does not apply to this harness; the matrix's "bound to the cancel scope that the stage runs in" holds.
- The base keeps the stream ends it got in `_stream_ends`, only to close them. `ProcessorStage` keeps its own `_consumer` and `_producer`, so no attribute of the base is narrowed.
- `_stage.py` imports `Handler` and `HandlerMethod` under `TYPE_CHECKING` only (Ruff TC): the bound of a type parameter is evaluated lazily.
- Tests beyond the matrix rows, each for a statement of Boundaries:
  - a stream error propagates from `run()` and both ends are still closed;
  - the stage closes both ends after the last message;
  - `StageFailure` is frozen;
  - a failure description does not repeat the cause's message;
  - the first failure cancels the bound scope.
- Matrix audit: each row has a covering test that ran and passed.
  - Results sent on: `test_each_result_is_sent_on_with_the_carrier_and_message_index_of_its_input`, `test_the_stage_closes_its_producer_and_its_consumer_after_the_last_message`.
  - Worker thread: `test_handle_runs_in_a_worker_thread_and_not_in_the_event_loop_thread`.
  - Call span: `test_each_call_span_is_a_child_of_the_outer_span_of_its_envelope_and_current_in_handle`.
  - Span covers only the call: `test_a_call_span_covers_only_the_handler_call`.
  - One call at a time: `test_the_stage_makes_one_handler_call_at_a_time`.
  - Handler raises: `test_a_raising_handler_leaves_an_error_span_records_the_failure_and_cancels_the_scope`.
  - Second failure: `test_a_second_failure_is_recorded_on_its_own_span_and_not_in_the_run_control`.
  - Cancelled before a call: `test_no_handler_call_starts_after_the_scope_is_cancelled`.
  - Cancelled while a call runs: `test_a_run_cancelled_while_a_call_runs_waits_for_the_call_and_sends_nothing_on`.
  - Failure description: `test_a_failure_description_names_the_pipeline_the_stage_the_handler_and_the_method`.
  - Stop description: `test_the_stop_description_before_a_failure_is_the_cancelled_text`, `test_after_two_failures_the_run_control_keeps_and_describes_the_first`.
  - Fail without a scope: `test_a_failure_without_a_bound_scope_is_kept_and_cancels_nothing`.
- Mutation probes. A scratch script outside the repository patched `yapypl._stage` at runtime and ran `tests/_stage/test_processor.py`; no file of the repository was changed. Without a patch: 23 passed. Nine of ten patches made tests fail:
  - `abandon_on_cancel=True`: 2 failed;
  - no close in `Stage.run`: 10 failed, by the deadline of `anyio.fail_after` or by the closed-ends assertion;
  - `RunControl.fail` without the cancel: 2 failed;
  - the last failure kept: 2 failed;
  - `RunControl.fail` that keeps nothing: 5 failed;
  - the parent taken from the current context: 1 failed;
  - a call index that never counts: 1 failed;
  - `Stage.run` without the catch of `HandlerFailedError`: 2 failed;
  - the handler called on the event loop thread: 4 failed.
- The tenth patch, `_call` without `checkpoint_if_cancelled`, left all 23 tests passing. AnyIO 4.16.0's `to_thread.run_sync` starts with a checkpoint of its own, so no handler call starts in either case. The checkpoint of design §6.1 step 1 is in the code, but no test tells its absence.
- Flakiness probe: the test file ran 60 times, 12 runs at once, in separate processes: 0 failed.
- Requirement 13 review, by the implementer:
  - `_control.py` holds the two templates; `_stage.py`, `_processor.py` and `__init__.py` hold no string apart from docstrings. Both descriptions are built through `error_message` and `quoted`.
  - The test file writes out the two texts (`FAILURE_TEXT`, `CANCELLED_TEXT`) as the test of their owner. Its other literals are test input data (Requirement 13.8), each a named constant. Roles, methods, span names and attribute keys come from `HandlerRole`, `HandlerMethod`, `call_span_name`, `outer_span_name` and `SpanAttribute`.
- The implementer ran no `git add` and no `git commit`.
- Orchestrator's account. The notes above were written by the implementer, a subagent of this bmad-build run that saw only the plan. The orchestrating session read the whole diff since the baseline (1,004 added lines in 8 files) and ran the five commands of V on that tree itself. Each exited with code 0:
  - `ruff format --check`: 33 files already formatted.
  - `ruff check`: passed.
  - Pyright: 0 errors; it prints that `examples` does not exist.
  - `lint-imports`: 33 files and 45 dependencies analysed, 3 contracts kept, 0 broken.
  - pytest: 220 passed.

  It also checked these points itself:
  - `uv run --locked pytest tests/_stage/test_processor.py -v` lists the 23 new tests, each `PASSED`, none skipped. The mapping of the twelve matrix rows above agrees with that list and with the test bodies.
  - `run_in_call_span` and `to_thread` match only `_stage.py` in `src/yapypl/_stage/`.
  - Every `HandlerFailed` in `.kiro/`, `src/` and `tests/` reads `HandlerFailedError`: three in `design.md`, one in `tasks.md`, four in `_stage.py`.
  - No suppression comment is in `src/yapypl/_stage/`, `tests/_stage/` or `tests/stubs.py`.
  - `git status` shows only the files of Execution and this plan; `uv.lock` is unchanged.

  `tests/_stage/test_processor.py` is marked intent-to-add (`git add --intent-to-add`), so that the diff since the baseline includes it; nothing else is staged. The mutation and flakiness probes are the implementer's; the orchestrating session did not repeat them.
- After review pass 1, the implementer (the same subagent, re-engaged) applied the ten patches of the triage log and ran the three test files that cover its edits: 145 passed. The orchestrating session read the patched code and reran the five commands of V on the patched tree. Each exited with code 0:
  - `ruff format --check`: 33 files already formatted.
  - `ruff check`: passed.
  - Pyright: 0 errors.
  - `lint-imports`: 33 files and 45 dependencies analysed, 3 contracts kept, 0 broken.
  - pytest: 238 passed: the 197 earlier tests, 27 in `test_processor.py`, and 14 more cases in `test_handler.py` for the two new stubs.

  The diff file was rewritten. The patches change the record above in these points:
  - `test_processor.py` has 27 tests, not 23. The matrix rows keep their covering tests; the mutation counts describe the tree before the patches.
  - `FAILURE_TEXT` and `CANCELLED_TEXT` are built with `error_message`, `quoted` and the owners' names; only the words of the two templates are literals.
  - `Stage.__init__` takes `consumer` and `producer` as required keyword arguments.
  - Two more files changed, both tests of earlier tasks: `tests/_handler/test_handler.py` and `tests/_stage/test_producer_consumer.py`.
- Probes of the orchestrating session during triage, in scratch files outside the repository:
  - Row 27: an envelope is handed to a waiting `ProcessorStage`, and its scope is cancelled after N further turns of the event loop. N = 0 or 1: no handler call. N = 2 or 3: the handler is called although it had not started when the scope was cancelled.
  - Row 27, the proposed guard: with `anyio.from_thread.check_cancelled()` called in the worker thread before the handler, N = 0 to 3 give no handler call; the stage ends by the cancellation and no failure is recorded.
  - Row 26a: Ruff B023 flags a lambda over the loop variable that is passed to an awaited call in the loop body. The Code Map had stated this before it was probed; the probe confirms it.

## Plan Change Log

## Review Triage Log

**Pass 1, 2026-11-30, thorough: intent alignment (IA), verification gap (VG), blind hunter (BH), edge-case hunter (EC).** Verdicts: high 0, medium 3, low 22, false 10, maybe-false 0. Ten patches, two defers, no loopback. Rows that share a root say so.

| # | Lens | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- |
| 1 | IA | The spec text moved in this change: `HandlerFailed` became `HandlerFailedError` in design §6.1, §6.3 and task 6.3, design §11 gained a sentence, and `tests/stubs.py` gained two stubs; the diff shows no decision. | false | reject | Both spec edits are Yuri's decisions of 2026-11-30, recorded in the frozen block: the name after Ruff N818 rejected `HandlerFailed`, and the §11 sentence with his approval of the plan. The two stubs follow that sentence. |
| 2 | IA | `_call` puts the whole thread call inside `except Exception`, so an exception of `annotate` or of the span's start is also recorded as the handler's failure; §6.1 step 4 says "if `invoke` raises". | low | reject | Real: an exception of a span processor or of the thread start would be described as "failed in handle", while `StageFailure.cause` stays the true exception. Unlikely in everyday use: the design's two `annotate` functions cannot raise. Telling the two apart needs a tagging wrapper in the worker thread, more than a direct correction; left uncaught, such an exception would leave `run()` as an exception group. |
| 3 | IA | `RunControl.fail` without a bound scope keeps the failure and cancels nothing; §6.5 does not define this case. | false | reject | The case is the row "Fail without a scope" of the approved matrix, named to Yuri at Checkpoint 1. |
| 4 | IA | The producer is closed by the `finally` of `Stage.run`, not by the processor's loop as §6.4 words it. | false | reject | §6.1 says that `Stage.run` always closes both ends. After the loop the producer is closed, which is what §6.4 asks; `test_the_stage_closes_its_producer_and_its_consumer_after_the_last_message` checks it. |
| 5 | IA | The tests run one stage in a cancel scope of the test; the cancellation, and the first failure of the "second failure" test, come from the test and not from another stage in a task group. | false | reject | Task 6.1 asks for this surface: "running a `ProcessorStage` between a test feeding side and a test receiving side". Runs of several stages in one task group are task 10 (`tests/test_pipeline.py`, 4.1–4.6 in design §11). |
| 6 | IA | Written but exercised by no test: a stage without a consumer or a producer, `annotate`, `message_index=None`, the counts of the other methods. | medium | patch | Same root as row 14; see there. |
| 7 | IA | `StageFailure.description` and `stop_description()` are tested as text only; their consumers do not exist. | false | reject | The consumers are the feeder stage (task 7) and `PipelineRunError` (task 10). Task 6 owns the two texts, and its tests check them as the tests of their owner. |
| 8 | IA | The diff shows ticks, not that V passed, that the Requirement 13 review was done or that the tests failed first. | false | reject | Implementation Notes record the red run and V. The orchestrating session ran the five commands itself, before and after the patches. |
| 9 | IA | The tests of `RunControl` and `StageFailure` live in `test_processor.py`, whose heading in task 6.1 names only the stage. | false | reject | A decision of this plan (Design Notes), named to Yuri at Checkpoint 1 and approved: design §3.3 lists no other test file for `_control.py`. |
| 10 | VG | `tests/_handler/test_handler.py`: the `STUBS` list, commented "Every stub handler", lacks the two new stubs. | low | patch | Real: the list drives seven contract tests and held nine of the eleven stubs. Fix: both stubs added with their imports; 14 more cases, all pass. |
| 11 | BH | No test fails when `checkpoint_if_cancelled` is removed from `_call`. | false | reject | True as a fact, and the implementer had reported it. But no behaviour changes without the line: AnyIO's `to_thread.run_sync` starts with a checkpoint of its own, and `test_no_handler_call_starts_after_the_scope_is_cancelled` checks the behaviour. The proposed fix asserts the private call count, not behaviour. The line stays, as design §6.1 step 1 asks. |
| 12 | BH | `entered()` waits `RELEASE_WAIT_SECONDS` (5 s) in a worker thread, inside a `fail_after` of 2 s: a stage that never calls its handler fails the test only after 5 s. | low | patch | Real: the wait in the thread cannot be abandoned. Fix: the helper waits at most `DEADLINE_SECONDS`; the import of `RELEASE_WAIT_SECONDS` is removed. |
| 13 | BH | No test runs a stage whose input ends without a message. | low | patch | Real. Fix: `test_a_stage_whose_input_ends_without_a_message_makes_no_call_and_closes_its_ends`. |
| 14 | BH | Parts of the `Stage` base have no test: `annotate`, `message_index=None`, the count of each method, a stage with one stream end. One counter for all methods would pass. | medium | patch | Real: a wrong count or a lost `annotate` would first show in task 8 or 9, or not at all if their tests do not pin `yapypl.call.index` of `finish()`. Fix: `test_each_method_has_its_own_call_count_and_a_call_without_a_message_is_annotated` calls `_call` directly (call indexes 0, 1, 0, 2; `SPLITTER_PARTS` set; no `MESSAGE_INDEX`), and `test_a_stage_with_one_stream_end_closes_the_end_it_got` runs a test-only `Stage` subclass with one end. The implementer's probe with one shared counter now fails. |
| 15 | BH | A handler that raises `StopIteration` gets AnyIO's `RuntimeError` as `StageFailure.cause`. | low | reject | Real: AnyIO's `WorkerThread._report_result` wraps it. The original is the `__cause__` of that `RuntimeError`, so the chain is kept. Unlikely in everyday use, and Python does the same to a generator (PEP 479). The fix is a branch in `_call` that depends on AnyIO's wrapper. Named in the final report. |
| 16 | BH | The docstrings of `HandlerFailedError` and `Stage.run` say that the failure "is in the run control", which "has cancelled the run". | low | patch | Real: a later failure is not kept, and without a bound scope nothing is cancelled. Fix: both docstrings say that the failure was given to the run control, which keeps only the first failure and then cancels the bound scope. |
| 17 | BH | `consumer` and `producer` of `Stage.__init__` default to `None`: a subclass that forgets to pass an end still type-checks, and that end is never closed. | low | patch | Real for the subclasses of tasks 7–9. Fix: both are required keyword arguments, still typed `Consumer \| None` and `Producer \| None`; a stage without an end passes `None`. The sketch in Design Notes is updated to match. |
| 18 | BH | `RunControl` accepts a `fail` before `bind` and a second `bind`; the docstring of `bind` names neither. | low | patch | Real as a gap in the docstring. Only a wiring mistake reaches either order, and the approved matrix defines `fail` without a scope; raising would add an error path and a message. Fix: the docstring of `bind` says that the scope is bound once, before a stage starts, and that a failure kept earlier does not cancel a scope bound later. |
| 19 | BH | `_call` reads the handler's `role`, `name` and `description` on every call and again on a failure; an application could override these properties. | low | reject | Design §4.2 makes the three fields fixed properties of the handler base. An override that raises or changes is outside that contract, and no code of the repository does it. The fix adds three attributes to the base for a case nobody showed. |
| 20 | BH | The row of `test_processor.py` in design §11's coverage map names neither the tests of `_control.py` nor 3.3, 3.4, 4.1, 4.3, 4.4 and 13.6. | false | reject | The map names, for each criterion, a file that covers it; its rows for 3.x and 4.x name `tests/test_pipeline.py`. Task 11.4 audits Requirements 1–7 and 14, each "covered by at least one test". More coverage in this file makes no row wrong. |
| 21 | BH | Test helpers and constants repeat those of `test_spans.py` and `test_producer_consumer.py`; tasks 7–9 need the same harness. | low | reject | Real: `application_span`, `context_of_finished` and the exception-event check are also in `tests/_tracing/test_spans.py`. But design §3.3 lists no shared place for test helpers, and task 5 kept its fixture local for that reason. A shared place is a new file and Yuri's decision: recorded in Design Notes for the plan of task 7, and named in the final report. |
| 22 | BH | `records_exception` finds the type, the message and the stack trace anywhere among the event's attribute values, and returns a bool. | low | reject | The same check, without OpenTelemetry's key names, was accepted in the review of task 4 (`test_spans.py`, lines 520–531). A check by key needs a literal of OpenTelemetry's or a new declared dependency. The event is the work of `run_in_call_span`, which task 4 tests. |
| 23a | BH | `BlockingProcessor` repeats the wait of `BlockingFeeder`: two events, the wait and the `TimeoutError`. | low | reject | Real: the rule is written twice. One owner means a helper that `BlockingFeeder` uses too, a refactor of a stub that has no test before task 7: more than a direct correction. Recorded in Design Notes and named in the final report. |
| 23b | BH | The docstring of `BlockingProcessor` says that every call waits for a release, but `release` stays set. | low | patch | Real. Fix: the docstring says that `release` stays set after the first release, so every later call goes straight on. |
| 24 | BH | `FAILURE_TEXT` and `CANCELLED_TEXT` also write out `_core`'s prefix and quotes and the values of the file's own constants. | low | patch | Real (PY-4.5: names first). Fix: both are built with `error_message`, `quoted` and the owners' names; only the words of the two templates are literals. |
| 25 | BH | `tests/_stage/test_producer_consumer.py` still imports from the private files of `_stage`. | low | patch | Real since this change publishes the three names (PY-4.5); the task 5 plan chose the private imports "because task 6.3 publishes them". Fix: one import from `yapypl._stage`. |
| 26a | BH | Design §6.4 writes `invoke` as a `lambda` over the loop variable, which Ruff B023 rejects. | low | defer | Real: probed during triage with the pinned Ruff. The code uses `functools.partial`. The text is in the approved design, and tasks 8 and 9 meet it: entry in `deferred-work.md`. |
| 26b | BH | Design §6.4 says that the processor "closes its producer" after the loop. | false | reject | Same as row 4. |
| 27 | EC | The scope is cancelled while `to_thread.run_sync` is in the shielded checkpoint of AnyIO's thread limiter, after `checkpoint_if_cancelled`: the handler call still starts, against Requirement 4.1. | medium | defer | Real: probed during triage (Implementation Notes). The code is design §6.1 steps 1 and 3 as written, so the cause is in the approved design, not in this change. A check in the worker thread closes the window in a probe, but it changes step 3: entry in `deferred-work.md`, Yuri's decision. |
| 28 | EC | A handler's `StopIteration` reaches `_call` as AnyIO's `RuntimeError`. | low | reject | Same as row 15. |
| 29 | EC | A tracer, a span processor, `annotate` or the thread start that raises is reported as the handler's failure. | low | reject | Same as row 2. |
| 30 | EC | A handler that raises a `BaseException` outside `Exception` leaves no `StageFailure` and no cancelled scope. | low | reject | As designed: §6.1 step 4 names `Exception`, and the plan's Never forbids a catch of `BaseException`. `SystemExit` and `KeyboardInterrupt` must not become a handler failure, and a synchronous handler that raises `asyncio.CancelledError` is far-fetched. Named in the final report. |
| 31 | EC | A `bind()` after `fail()`, or a second `bind()`, leaves the new scope uncancelled. | low | patch | Same as row 18. |
| 32 | EC | A `fail()` after the bound scope was cancelled from outside makes `stop_description()` name a failed handler. | low | reject | It needs a handler that raises after a cancellation from outside. Requirement 6.13 allows either description, and a handler did fail; the cancellation still leaves `run()` unchanged (§5.2). The fix changes "keeps the first failure" of §6.5. |
| 33 | EC | `handle()` may return `None` or another object that is not a `Message`; the next stage is then blamed. | low | reject | Out of scope by the requirements: "Runtime checks that neighbouring stages exchange compatible message types". Pyright reports such a handler. |

## Design Notes

- **The base and its subclasses.** `Stage` is generic in its handler type, so each subclass reads its own handler's methods. The base takes both stream ends, each of which may be `None`, and closes those it got; a subclass requires its own ends and keeps them under its own names. Since review pass 1 (triage row 17) both are required keyword arguments: a stage without an end passes `None`.

  ```python
  class Stage[HandlerT: Handler](ABC):
      def __init__(self, handler: HandlerT, *, index: int, pipeline_name: str, tracer: Tracer,
                   control: RunControl, consumer: Consumer | None,
                   producer: Producer | None) -> None: ...
      async def run(self) -> None: ...        # the loop; HandlerFailedError ends it; finally closes
      @abstractmethod
      async def _loop(self) -> None: ...      # the role's own loop (D3)
      async def _call[T](self, method: HandlerMethod, invoke: Callable[[], T], parent: Context,
                         message_index: int | None,
                         annotate: Callable[[Span, T], None] | None = None) -> T: ...

  class ProcessorStage(Stage[ProcessorHandler[Any, Any]]): ...   # consumer and producer required
  ```

- **Fit with tasks 7–10**, checked with a probe that passes Pyright strict and runs all four loops in one task group:
  - feeder (§6.3): `_call(PRODUCE, self._next, context_of(outer), index, mark_exhausted_step)`; it catches `HandlerFailedError` and the cancellation class around the call, reads `self._control.stop_description()` and re-raises;
  - splitter (§6.4): `_call(HANDLE, <tuple of parts>, parent_context(carrier), index, mark_splitter_parts)`;
  - collector (§6.4): `_call(FINISH, self._handler.finish, root_context(), None)`, with a call count of its own for each method;
  - pipeline (§5.2): `RunControl(name)`, `bind(task_group.cancel_scope)`, then `failure.description` and `failure.cause`.
- **`_call`.** The count of `method` is read into `CallSpanInfo` and then incremented, after the checkpoint and before the thread. Only the thread call is inside `except Exception`; `HandlerFailedError` is raised `from` the handler's exception, without a message of its own.
- **`RunControl.fail`.** The first failure is kept and the bound scope is cancelled; a later failure changes nothing. Without a bound scope the failure is kept and nothing is cancelled: the pipeline always binds before it starts a stage (§5.2), so this state is not an error message of its own.
- **The templates** use the placeholders of design §8.3: `{p}`, `{role}`, `{h}`, `{index}`, `{method}`. `description` and `stop_description()` fill them through `quoted` and wrap the text in `error_message`.
- **Closing.** A stage's ends are closed only in the `finally` of `Stage.run`. That is also the close "after the loop" of design §6.4, so `ProcessorStage` closes nothing itself.
- **The two stubs** (`tests/stubs.py`):
  - `RecordingProcessor(UpperProcessor)` records, for each `handle()` call, the thread's ident and the span context of the current span;
  - `BlockingProcessor(UpperProcessor)` has `entered` and `release` events as `BlockingFeeder` has; each `handle()` call sets `entered`, waits for `release` (a `TimeoutError` after `RELEASE_WAIT_SECONDS`), and then raises the exception it was created with, or returns as its base does.
- **Where the tests of `RunControl`, `StageFailure` and the templates live.** In `tests/_stage/test_processor.py`: design §3.3 lists no other test file for `_control.py`. As tests of an owner they write out the two texts (Requirement 13.7).
- **The commit** is made by the orchestrating bmad-build session after review. The implementer runs no `git add` or `git commit`.
- **Repetition, recorded after review pass 1** (triage rows 21 and 23a). Two things are written twice on purpose for now:
  - `tests/_stage/test_processor.py` has its own harness (`Harness`, `StageRun`) and repeats small helpers of `tests/_tracing/test_spans.py`. Design §3.3 lists no shared place for test helpers, and the stage tests of tasks 7–9 need the same harness: a shared place is Yuri's decision.
  - `BlockingProcessor` repeats the wait of `BlockingFeeder`. One owner means a helper that `BlockingFeeder` uses too; that stub has no test before task 7.

## Verification

**Commands** (from the repository root, without `cd`):
- `uv run --locked pytest` after 6.1, before 6.2 -- expected: non-zero exit, an import error for a name of task 6.
- `uv run --locked ruff format --check` -- expected: exit 0, 33 files already formatted.
- `uv run --locked ruff check` -- expected: exit 0.
- `uv run --locked pyright` -- expected: exit 0, 0 errors (it still prints that `examples` does not exist).
- `uv run --locked lint-imports` -- expected: exit 0, 3 contracts kept, 0 broken.
- `uv run --locked pytest` -- expected: exit 0, all pass, the 197 earlier tests among them.
- `git -C /Users/lissdx/dev/ai-engineering/yapypl status --short --untracked-files=all` -- expected: the files of Execution and `_bmad-output/`.

**Manual checks:**
- Requirement 13: the source of task 6 holds no meaningful string except the two templates; the tests write a literal only for the two texts they check as tests of the owner.
- The signatures against design §6.1 and §6.5, and the six published names against task 6.3.
