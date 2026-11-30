---
title: 'Task 10: Errors, the pipeline and tracing configuration'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: '16899f8c456c427512973b02f0e3cf26b095a7b3'
route: full
route_source: auto
risk: high
review: thorough
review_source: pinned
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
context:
  - .kiro/steering/architecture.md
  - .kiro/steering/python.md
  - .kiro/steering/implementation-rules.md
  - .kiro/specs/build-a-pipeline-library-with/requirements.md
  - .kiro/specs/build-a-pipeline-library-with/design.md
  - .kiro/specs/build-a-pipeline-library-with/tasks.md
  - docs/PROJECT_MAP.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `_pipeline.py`, `_errors.py` and the package's `__init__.py` are placeholders. The finished stages cannot be assembled or run, and the library has no public entry point (task 10 of `tasks.md`).

**Approach:** Implement design §5, §8.3 and §9 on the existing interfaces of `_stage`, `_tracing`, `_handler` and `_core`: the build rules with `BuildErrorText`, `run()`, the two error classes, and the re-export of eight public names. Tests come first and work through the public `Pipeline`.

**Success signal:** Step 10.4 of `tasks.md` passes (standard verification V and the Requirement 13 review), and task 10 with 10.1–10.4 is ticked.

## Boundaries & Constraints

**Always:** Implementer and reviewers read the seven `context:` files in full. Write the tests, see them fail, then implement. Every build-error text goes through `_core`'s `error_message` and `quoted`; the run-error text is `StageFailure.description`, never rebuilt. Use `_stage`, `_tracing`, `_handler` and `_core` only through their `__init__.py`. Every command runs with `--locked`, and `uv.lock` stays unchanged. Tests never set the global tracer provider or the global propagator. All evidence goes into this plan. Thorough review, then one local commit; no push.

**Never:** Tasks 11–13: `format_span` and its re-export, `tests/test_api.py`, `tests/_tracing/test_format.py`, the examples, new README sections. No change to the production code of `_stage`, `_tracing`, `_handler` or `_core`, to the approved spec or to dependencies. No project file outside design §3.3 (`_bmad-output/` is exempt). No structured fields on `PipelineRunError`, no span over a whole run, no runtime check of message types. No other workflow skill and no separate evidence files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Build and run | Feeder, processors and splitters in any order, collector | `run()` returns the exact object `finish()` returned; messages arrive in feeder order, a splitter's parts in returned order | None |
| Smallest and empty | Feeder and collector only; a feeder that yields nothing | Runs; `finish()` is called once and its value returned | None |
| Empty pipeline name | `Pipeline("")` | No pipeline | `PipelineBuildError`, `EMPTY_PIPELINE_NAME` |
| Order rules | A second feeder; a processor, splitter or collector before a feeder; one of these three after the collector | The pipeline is unchanged | `FEEDER_NOT_FIRST`; `NO_FEEDER`; `AFTER_COLLECTOR` |
| Handler rules | In each `add_*`: empty name; empty description; a name already used | The pipeline is unchanged | `EMPTY_HANDLER_NAME`; `EMPTY_DESCRIPTION`; `DUPLICATE_HANDLER_NAME` |
| Incomplete run | `run()` without a feeder or without a collector | No handler call; the pipeline can still be completed and run | `INCOMPLETE` |
| Started | `run()` or any `add_*` after a `run()` started: while it runs, after success, after failure | No handler call | `ALREADY_STARTED` |
| Handler failure | A call raises in each role: `produce()`, an iterator step, processor, splitter, collector `handle()`, `finish()` | No new handler call; `finish()` is not called unless it is the failed call | One `PipelineRunError`, no exception group; its text is the failure's `StageFailure.description`; `__cause__` is the raised exception |
| Failure while another call runs | Another stage's call is in its worker thread at the first failure, and raises later | `run()` raises only after that call returned | The error describes the first failure; both call spans end `ERROR` with their exception |
| External cancellation | The task awaiting `run()` is cancelled during a blocked handler call | `run()` ends only after the call returned; `finish()` is not called | The backend's cancellation propagates; no `PipelineRunError` |

</frozen-after-approval>

## Code Map

- `src/yapypl/_pipeline.py`, `src/yapypl/_errors.py`, `src/yapypl/__init__.py` -- docstring-only placeholders; this task fills them.
- `src/yapypl/_stage/__init__.py` -- publishes the four stages, `Producer`, `Consumer`, `Envelope`, `RunControl`, `StageFailure`. Stage constructors take keywords `index`, `pipeline_name`, `tracer`, `control`, and `consumer`/`producer` as the role has them. `Stage.run()` returns after its own handler failure and closes its stream ends in every case. `CollectorStage.result` exists only after `finish()` returned. Do not change.
- `src/yapypl/_stage/_control.py` -- `RunControl(pipeline_name)`, `bind(scope)`, `failure`; `StageFailure.description` owns the run-error text and `cause` is the handler's exception. Do not change.
- `src/yapypl/_tracing/__init__.py` -- `tracer_for(provider)`: the only tracing name `_pipeline.py` needs.
- `src/yapypl/_core/__init__.py` -- `error_message`, `quoted`.
- `src/yapypl/_handler/__init__.py` -- the four bases; `role`, `name`, `description` are plain strings.
- `tests/stubs.py` -- reuse `StubMessage`, `ListFeeder`, `UpperProcessor`, `WordSplitter`, `ListCollector`, the `Raising*` stubs of every role (`RaisingProduceFeeder`; `RaisingCollector` takes the method), `BlockingFeeder`, `BlockingProcessor(error)`, `BlockingCollector`, the `Recording*` stubs. Add a stub only when a test cannot be written with these.
- `tests/_stage/harness.py` -- reuse `until`, `entered`, `DEADLINE_SECONDS`, `application_span`, `attribute`, `ids`, `parent_ids`, `context_of_finished`, `records_exception`. The rule "which span is a call span, which an outer span" lives in `Harness.call_spans` and `Harness.outer_spans`.
- `tests/conftest.py` -- `span_exporter`, `anyio_backend`; async tests carry `@pytest.mark.anyio`.
- `tests/_tracing/test_spans.py:371` -- the pattern for "the global propagator is unchanged": identity before and after.

## Tasks & Acceptance

**Execution:**

- [x] `tests/test_pipeline.py` -- write the tests of the matrix and of the pipeline criteria below; build expected error texts from `BuildErrorText`, `error_message` and `quoted`; one owner test writes out the nine texts of design §8.3 -- task 10.1.
- [x] `tests/test_tracing_config.py` -- write the tests of the tracing criteria below -- task 10.2.
- [x] `tests/_stage/harness.py`, `tests/stubs.py` -- add only what the two new files share with the stage tests or cannot build from existing stubs; existing stage tests keep their assertions -- one owner per helper.
- [x] Run `uv run --locked pytest tests/test_pipeline.py tests/test_tracing_config.py` and record the expected failure here -- tests first.
- [x] `src/yapypl/_errors.py` -- `PipelineBuildError` and `PipelineRunError`, each directly from `Exception`; the `PipelineRunError` docstring says that exception messages written by handlers reach the trace -- 4.6, 7.5.
- [x] `src/yapypl/_pipeline.py` -- `BuildErrorText` and the generic `Pipeline` of design §5 -- task 10.3.
- [x] `src/yapypl/__init__.py` -- re-export `Pipeline`, `Message`, the four handler bases and the two errors with same-name aliases -- design §4.1 without `format_span`.
- [x] Run V; review the change against Requirement 13, boundaries and privacy; record the results here -- task 10.4.
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- after the thorough review and a passing V, tick task 10 and 10.1–10.4 only.

**Acceptance Criteria:**

- Given a four-stage pipeline run inside an application span, when it handles several messages, then every call span carries the pipeline's name and its handler's 0-based position as stage index, the call spans of one message are children of that message's outer span, `finish()` is the root of its own trace, and no span covers the run or has the application span as parent.
- Given a pipeline built without `tracer_provider`, when the global provider is replaced after the build and before `run()`, then the run's spans go to that provider, with the scope name `LIBRARY_NAME` and the installed version.
- Given no SDK provider, when the same pipelines run, then results and errors equal those of a run with an SDK, and handlers see a current span that does not record.
- Given a successful and a failed run, when each ends, then `trace.get_tracer_provider()` and `propagate.get_global_textmap()` return the same objects as before.
- Given a run whose messages, parts and result hold marker texts, when the names, attributes, events and statuses of all finished spans are scanned, then no marker text, message `repr` or result appears.
- Given a collector blocked in its first `handle()`, when the feeder goes on, then it takes at most two steps until the collector is released.
- Given `add_collector(ListCollector(...))`, when Pyright checks the tests, then `assert_type(await pipeline.run(), list[StubMessage])` passes; every `add_*` returns the same object.
- Given the project environment, when the eight names are imported from `yapypl`, then each is the object of its private module, `yapypl` has no `format_span`, and `Exception` is the only base of both error classes.
- Given the finished change, when V runs, then all five commands pass, `uv.lock` is unchanged, and only task 10 and 10.1–10.4 are newly ticked.

## Implementation Notes

- 2026-11-30: Yuri approved this plan and continued the build. The implementer subagent does the first eight execution tasks: the tests, their observed failure, the implementation, V and its own review against Requirement 13. It records its commands and results under `## Verification` and its decisions here. It does not tick `tasks.md`, does not commit and does not start the thorough review; the parent session does these after its report. No evidence file is written anywhere: diffs are read directly from version control.
- 2026-11-30, implementer: the first eight execution tasks are done. `tasks.md` is not ticked, nothing is committed, and the thorough review has not started. Changed files: `src/yapypl/_errors.py`, `src/yapypl/_pipeline.py`, `src/yapypl/__init__.py`, `tests/_stage/harness.py` (changed); `tests/test_pipeline.py`, `tests/test_tracing_config.py` (new). `tests/stubs.py` is unchanged: every test is written with the existing stubs.
- Decisions inside the contract (private choices, no new convention):
  - **Where the pipeline keeps its handlers:** three private places instead of one list of `Handler`: the feeder, the processors and splitters in order, and the collector. Design §5.1 words this state as "an ordered list of handlers"; the rules, their order and the stage indexes are the same. The order rules become presence checks, and `run()` gives every stage constructor a handler of its own static type, without a cast. A processor or splitter stage is chosen with `isinstance(handler, ProcessorHandler)`.
  - **One private function builds every build error:** `_build_error(text, pipeline_name, handler=None)` fills the template, passes it through `error_message` and returns the `PipelineBuildError`. `EMPTY_PIPELINE_NAME` goes through it too; `str.format` ignores the part a text does not name.
  - **`BuildErrorText` is a `StrEnum`**, like `SpanAttribute`, `MessageKind`, `HandlerRole` and `HandlerMethod`. Its members are in the order of design §8.3.
  - **The duplicate-name rule cannot be reached through `add_feeder`:** a pipeline that takes a feeder has no handler yet, and a second feeder gets `FEEDER_NOT_FIRST` first. The tests check the rule for the three other add methods, against the name of the feeder and of a processor.
- Decisions in the tests:
  - **Which criterion is tested where:** the first five acceptance criteria (trace shape of a four-stage run, global provider, no SDK, unchanged globals, privacy) are in `tests/test_tracing_config.py`; backpressure, typing and the eight names are in `tests/test_pipeline.py` with the matrix.
  - **"The pipeline is unchanged"** is checked by completing the pipeline, running it and reading the stage index and handler name of every stage from the call spans. A rejected handler that stayed would show under its own name or move a stage index.
  - **Backpressure** is observed through `Producer.send`, patched with `monkeypatch` as `tests/_stage/test_feeder.py` does. The test waits until the feeder's second send has started and then checks that only the first has returned. With a buffer of 1 the test fails each time (checked, see Verification).
  - **Cancellation** has three tests: the cancel scope of the task that awaits `run()`, the asyncio task itself (`task.cancel()`, the cancellation of a plain asyncio application), and a run that starts already cancelled, which calls no handler and leaves no stream open.
  - **No SDK:** the `Recording*` stubs keep the context of the current span, not the span. The test checks that every context is invalid without an SDK and valid with one: only the API's no-op span has an invalid context. No stub was added for `is_recording()`.
  - **The eight names:** `tests/test_pipeline.py` checks that each of the eight names of `yapypl` is the object of its private module, and that `Exception` is the only base of both errors. It does not check that `yapypl` has no other public name: that test would fail by design in task 11, whose `tests/test_api.py` owns the exact set. "Exactly eight, no `format_span`" was checked with a one-off script outside the repository (see Verification).
  - **Shared helpers:** `tests/_stage/harness.py` got `call_spans_of` and `outer_spans_of`; `Harness.call_spans` and `Harness.outer_spans` call them, and the stage tests are unchanged. Each new test file has a small builder `four_stages` of its own: they take different handlers, and the plan names no place for a helper that only the two new files share.
- Left as they are, for Yuri or the parent to decide:
  - the docstring of `src/yapypl/__init__.py` still says "publishes the nine public names": the design's wording; the ninth name comes in task 11;
  - design §11 and `docs/PROJECT_MAP.md` still describe `tests/_stage/harness.py` as shared by the stage tests, as this plan asks;
  - the two `four_stages` builders could become one if a shared place is decided.
- 2026-11-30, parent, after the implementer's report:
  - **Diff read directly:** the three production files and the two new test files in full, and `git diff` of `tests/_stage/harness.py` against the baseline. No diff file was written.
  - **Verification rerun by the parent:** the two new files -- 106 passed; `ruff format --check` -- 39 files already formatted; `ruff check` -- all checks passed; `pyright` -- 0 errors; `lint-imports` -- 3 contracts kept; `pytest` -- 397 passed; the `git diff --exit-code` of the lock file, `pyproject.toml` and the four lower modules -- exit 0.
  - **Matrix audit:** every row has a covering test, and all 106 collected tests of the two files ran and passed; none is skipped or deselected.
    - Build and run; smallest and empty: `test_the_smallest_pipeline_returns_the_exact_result_of_its_one_finish_call`, `test_messages_keep_the_feeder_order_and_parts_the_returned_order_in_any_stage_order`, `test_a_pipeline_takes_several_processors_and_splitters`.
    - Empty pipeline name: `test_an_empty_pipeline_name_is_rejected`.
    - Order rules: `test_a_second_feeder_is_rejected_also_after_the_collector_and_changes_nothing`, `test_a_stage_before_the_feeder_is_rejected_and_the_pipeline_stays_empty`, `test_a_stage_after_the_collector_is_rejected_and_changes_nothing`.
    - Handler rules: the three `test_a_handler_with_...` tests. The used-name rule runs for `add_processor`, `add_splitter` and `add_collector`; through `add_feeder` it cannot be reached.
    - Incomplete run: `test_an_incomplete_pipeline_calls_no_handler_and_can_still_be_completed_and_run`.
    - Started: `test_a_pipeline_whose_run_ended_rejects_every_add_and_a_second_run` (success and failure), `test_a_pipeline_whose_run_is_in_progress_rejects_every_add_and_a_second_run`.
    - Handler failure: `test_a_failing_call_in_each_role_makes_run_raise_one_error_that_describes_the_call`, six cases.
    - Failure while another call runs: `test_run_raises_the_first_failure_only_after_a_running_call_of_another_stage_returned`.
    - External cancellation: `test_a_run_cancelled_during_a_handler_call_waits_for_the_call_and_calls_no_finish`, `test_cancelling_the_asyncio_task_of_a_run_waits_for_the_call_and_propagates`.
  - Nothing is unfinished in the implementer's part. The thorough review comes next.

## Plan Change Log

## Review Triage Log

### Thorough review, pass 1 (2026-11-30)

Four lenses ran together: blind hunter, edge-case hunter, verification gap, intent alignment. Each read the change straight from version control (`git diff` of `src` and `tests` against the baseline, plus the two new test files in full; no diff file was written) and the seven `context:` files. The blind hunter's floor was 9 for 71.3 kB of content; it filed 13. Verdict counts: high 0, medium 3, low 22, false 6, maybe-false 0. The three medium rows are one root cause.

Checks made for this triage: the production files and both test files read in full by the parent; a probe script outside the repository, run as `uv run --locked python <script>`, for rows B2, E5 and E6; the installed OpenTelemetry API read for row E2.

| ID / lens | Finding | Verdict | Route | Evidence and disposition |
|---|---|---|---|---|
| V1 verification gap | No test reads the outer span of a feeder step that an outside cancellation stopped, so the pipeline name that `run()` gives to `RunControl` (`_pipeline.py:157`) is pinned by nothing | low | patch | Filed with its evidence: `RunControl("anything")` passes the suite, because the stage tests build their own control and the failure path takes the name from `StageFailure`. Fix: one test through `Pipeline.run()` with the fixture provider. |
| B1 blind | The same gap as V1 | low | patch | Same root cause as V1; one fix. |
| V2 verification gap, other | `assert spans_without_sdk == ()` in three tests of `tests/test_tracing_config.py` cannot fail | low | patch | True: the exporter belongs to the fixture's provider, which a pipeline built without a provider never gets. The non-recording spans are really checked by the `is_valid` assertions of the third test. Fix: remove the assertion, assert the precondition, rename. |
| B3 blind | The same, and the no-SDK state of the process is assumed, not asserted | low | patch | Same root cause as V2. With `OTEL_PYTHON_TRACER_PROVIDER` set the tests would run against a real provider without saying so. Fix with V2: assert that the global provider is the API's proxy. |
| B4 blind | Nothing pins that `FEEDER_NOT_FIRST` is checked before the handler's own rules | low | patch | True: the second-feeder test adds a valid, unused name, and the order test covers only `NO_FEEDER` and `AFTER_COLLECTOR`. Swapping the two checks in `add_feeder` would pass. Fix: two more cases. |
| B5 blind | An outside cancellation together with a failure is untested through the pipeline | low | patch | True: the cancellation tests use calls that return normally. Only the order of the statements after the task group makes the cancellation win over `PipelineRunError` (Requirement 4.5). Fix: two tests with the existing stubs. |
| B12 blind | Two docstrings do not match the code | low | patch (b); reject (a) | (b) `_errors.py:7-9` promises more than three of the nine texts give: `EMPTY_PIPELINE_NAME` names no pipeline, `FEEDER_NOT_FIRST` does not name the rejected feeder, `EMPTY_HANDLER_NAME` gives only the role. Fix: reword. (a) `__init__.py:1` says "nine public names": the line predates this task, is the wording of design §3.3 for the finished package, and becomes true in task 11; changing it twice is churn. |
| E7 edge case | The privacy test's marker words are ordinary words, and the scan also reads the stack trace of the failing variant, which holds file paths | low | patch | True: `record_exception` writes the stack trace with its paths, and the scan is a substring test. A checkout path that holds `jasper`, `opal` or `onyx` fails the test although nothing leaked. Fix: made-up marker tokens. |
| B2 blind | `run()` handles only a recorded failure or a set result; a handler that raises a `BaseException` that is not an `Exception` leaves neither | medium | defer | Real, and the outcome differs from the filed one. Probe: a handler raising `asyncio.CancelledError` makes `run()` raise `ExceptionGroup('unhandled errors in a TaskGroup', [BrokenResourceError()])`; another `BaseException` gives `BaseExceptionGroup([<it>, BrokenResourceError()])`. No `AttributeError`. The stage ends without `RunControl.fail`, closes its stream ends, and the upstream send breaks before the scope is cancelled. Root cause: design §6.1 step 4 and `Stage._call` (task 6) treat only `Exception` as a failure; `_pipeline.py` follows §5.2. Rare, but the error is misleading when it happens. Yuri's decision; see `deferred-work.md`. |
| E5 edge case | `run()` can raise an exception group when a handler raises a non-`Exception` | medium | defer | Same root cause as B2. |
| E6 edge case | A handler that raises `asyncio.CancelledError` leaves `run()` without failure and without result | medium | defer | Same root cause as B2; the probe shows the exception group above, not an `AttributeError`. |
| V3 verification gap, other | `docs/PROJECT_MAP.md:114` says the harness is "Used by the tests of the four stages"; the two new test files use it too | low | defer | True, and known: the plan's design note keeps the wording and reports it. The fix edits the map and design §11, which are Yuri's; see `deferred-work.md`. |
| B10 blind | The same, for the map and for `design.md:700` | low | defer | Same root cause as V3. |
| B8 blind | `PUBLISHED` and its test in `tests/test_pipeline.py` hold knowledge that task 11.2 gives to `tests/test_api.py` | low | defer | True as a follow-up: today there is one owner, and the test proves task 10.3's re-exports. After task 11 the list would be a second, stale owner. Recorded for task 11; see `deferred-work.md`. |
| B6 blind | `_started` is set before the tracer lookup, which can raise | low | reject | True by reading (`_pipeline.py:149`, `:153-156`), and it is the order of design §5.1 and of the diagram in §5.2. It needs a broken provider configuration or missing package metadata, after which every run fails anyway. Changing the order changes the approved design. Reported. |
| E1 edge case | The same as B6 | low | reject | Same root cause as B6. |
| B7 blind | Every `add_*` accepts a handler of another role; the stage kind follows `isinstance` | low | reject | True for untyped code. The spec has no such rule (Requirement 1, design §5.1, nine texts), and Pyright rejects the call in typed code. A check would be a new build rule and a tenth text. Reported. |
| E3 edge case | The same as B7 | low | reject | Same root cause as B7. |
| B9 blind | Two `four_stages` builders and the same constants in both new test files | low | reject | The constants are test input (Requirement 13.8). Each builder pairs with its own file's expectations (`FOUR_STAGES`, `SPAN_COUNTS`); design §3.3 lists no place for a helper of only these two files, so a shared one needs a decision. Reported. |
| E9 edge case | The same as B9 | low | reject | Same root cause as B9. |
| B11 blind | `pipeline {p}: ` is written ten times, in `_pipeline.py` and `_control.py` | low | reject | True, and it is the form of design §8.3 and of `_control.py` since task 6. No literal is written twice (13.2); a shared prefix across two owners would be a new convention. The plan's design note says so; reported as an open decision. |
| B13 blind | `_NO_BUFFER` in `_pipeline.py` and `BUFFER_SIZE = 0` in two stage test files are two owners of "no buffer" | low | reject | True under PY-4.5. The fix changes two test files of earlier tasks and makes them import a file-private name of a higher module; that is a convention to decide, not a correction. Reported. |
| E2 edge case | A run that started with the API's proxy provider starts to record when the application sets the global provider during the run | low | reject | True by reading the API: `ProxyTracer` looks the real tracer up on every span until one exists. Call spans of messages in flight then have no parent. Setting the provider during a run is unusual, and design §7.1 names the proxy as the provider of a run without an SDK. Reported. |
| E4 edge case | A handler whose `__init__` skipped `super().__init__()` makes `add_*` raise `AttributeError` | low | reject | True by reading (`Handler.name` reads `_name`). The bases' docstrings state the rule, the error comes before any handler runs, and a guard would need a tenth text. |
| E8 edge case, claim | No test asserts that `yapypl` has no `format_span` or other extra name | low | reject | True, and by the split of the tasks: 11.2's `tests/test_api.py` owns the exact set, and a test of absence would fail by design in task 11. Checked once with a script outside the repository; see Verification. |
| I1 intent | `tasks.md` is not ticked, V results and the tests-first order are not in the diff | false | reject | The ticks come after the review by the execution rule; V and the observed first failure are recorded under Verification, and the parent reran V. |
| I2 intent | The tests take expected texts and several observations from private owners | false | reject | That is the project's rule for tests (AD-5, PY-4.5, Requirement 13.7). The words are pinned by the owners' tests: the nine build texts in `tests/test_pipeline.py`, the two run templates in `tests/_stage/test_processor.py`. The one empty observation is row V2. |
| I3 intent | The diff fixes choices the spec leaves open: feeder after collector, the order of the checks, blank strings, a rejected call changes nothing, the tracer before the streams | false | reject | Each is in the plan Yuri approved: the design notes and the frozen matrix. The stage kind by `isinstance` is row B7. |
| I4 intent | `tests/_stage/harness.py` changed and is imported by the root tests | false | reject | The plan asks for both, and design §11 lets a later task add to the harness. The wording of the map is row V3. |
| I5 intent | Tests go beyond the bullets of 10.1 and 10.2 | false | reject | Design §11's coverage map gives these criteria to the two files. |
| I6 intent | Handler names and error texts are repeated as literals across test files | false | reject | Input data of tests (Requirement 13.8), as in the stage tests. |

No intent gap and no bad plan: nothing loops back. Six patches go to the implementer (V1+B1, V2+B3, B4, B5, B12b, E7). Three entries go to `deferred-work.md` (B2+E5+E6, V3+B10, B8).

**Patches, applied by the same implementer subagent and read by the parent:**

- V1+B1: `test_a_run_cancelled_during_a_feeder_step_ends_the_outer_span_of_the_step_as_cancelled` in `tests/test_pipeline.py`, with the description taken from `RunControl(PIPELINE_NAME).stop_description()`.
- V2+B3: the three assertions that could not fail are gone from `tests/test_tracing_config.py`; each of the three tests first asserts that the global provider is the API's `ProxyTracerProvider`; two tests lost "records nothing" from their names.
- B4: `test_the_feeder_rule_is_checked_before_the_rules_of_a_second_feeder`, two cases.
- B5: `test_a_run_cancelled_during_a_call_that_then_raises_stays_cancelled` and `test_a_run_cancelled_after_a_failure_while_another_call_still_runs_stays_cancelled`. The wait of the two-failures test became the module-level helper `a_feeder_step_has_failed`, which the second new test shares; that test's assertions are unchanged.
- B12b: one sentence of the `PipelineBuildError` docstring in `src/yapypl/_errors.py`.
- E7: the marker words of `tests/test_tracing_config.py` are made-up tokens.

`src/yapypl/_pipeline.py` did not change in this round. The implementer reports that each new test fails against the defect it is for (a wrong name for `RunControl`, the swapped checks in `add_feeder`, a cancellation turned into `PipelineRunError`).

**Verification after the patches, rerun by the parent:** the two files -- 111 passed (99 and 12); `ruff format --check` -- 39 files already formatted; `ruff check` -- all checks passed; `pyright` -- 0 errors; `lint-imports` -- 3 contracts kept; `pytest` -- 402 passed; `git diff --exit-code` of `uv.lock`, `pyproject.toml`, the four lower modules, `tests/stubs.py`, `.kiro`, `docs` and `README.md` -- exit 0. All patch rows are closed. The three deferred entries are in `deferred-work.md`.

## Design Notes

- **Order of the build checks:** the order of design §5.1's table: started, feeder not first, no feeder, after collector, empty name, empty description, duplicate name. `add_feeder` after a collector therefore gives `FEEDER_NOT_FIRST`. A check runs before the pipeline changes, so a rejected call leaves it as it was. "Empty" is the empty string; nothing is trimmed.
- **`BuildErrorText`:** each member is the full text of its §8.3 row, as the two templates of `_control.py` are. Keep repeating `pipeline {p}:`: a shared prefix across two owners would be a new convention and needs Yuri's decision.
- **`run()`:** started check, completeness check, set started; then the tracer, from the given provider or from `trace.get_tracer_provider()`, called at that moment as an attribute of the `opentelemetry.trace` module; then one `anyio.create_memory_object_stream[Envelope](0)` per neighbouring pair, the stages, one task group with `control.bind(tasks.cancel_scope)`. After the group: `raise PipelineRunError(failure.description) from failure.cause`, or return the collector stage's result. The tracer comes before the streams, so nothing can fail between creating a stream and starting the stage that closes it.
- **Global provider in tests:** a test replaces the function `opentelemetry.trace.get_tracer_provider` with pytest's `monkeypatch` for its own duration. The real global provider is never set (Requirement 9.2).
- **Shared test helpers:** the two new test files import the helpers of `tests/_stage/harness.py` relatively (`from ._stage.harness import ...`); nothing is copied. For the span classification, add module-level functions there that the two `Harness` methods call. Design §11 and `docs/PROJECT_MAP.md` name the harness as shared by the stage tests; their wording stays and is reported.
- **Typing:**

  ```python
  pipeline = Pipeline(NAME).add_feeder(feeder).add_collector(ListCollector(...))
  assert_type(await pipeline.run(), list[StubMessage])
  ```

## Verification

**Commands:**

- `uv run --locked pytest tests/test_pipeline.py tests/test_tracing_config.py` -- expected: fails before the implementation, passes after it.
- `uv run --locked ruff format --check` -- expected: all files formatted.
- `uv run --locked ruff check` -- expected: no findings.
- `uv run --locked pyright` -- expected: 0 errors.
- `uv run --locked lint-imports` -- expected: three contracts kept.
- `uv run --locked pytest` -- expected: all tests pass, warnings count as failures.
- `git -C /Users/lissdx/dev/ai-engineering/yapypl diff --exit-code -- uv.lock pyproject.toml src/yapypl/_stage src/yapypl/_tracing src/yapypl/_handler src/yapypl/_core` -- expected: exit 0.

**Manual checks (if no CLI):**

- Requirement 13: every meaningful string of the change is named once by its owner, and both error texts are built through `_core`'s formats.
- `src/yapypl/__init__.py` publishes exactly the eight names.

**Observed by the implementer, 2026-11-30** (every command run from the repository root, at baseline `16899f8` plus the uncommitted change):

- Baseline, before any change: `uv run --locked pytest` -- 291 passed.
- Tests first: `uv run --locked pytest tests/test_pipeline.py tests/test_tracing_config.py` before the implementation -- exit code 2, `2 errors during collection`; both files stop at `ImportError: cannot import name 'Pipeline' from 'yapypl'`. The same command after the implementation -- 106 passed.
  - All tests passed on the first run of the implementation. One test was added after it and has never been seen failing: `test_a_run_that_is_cancelled_before_it_starts_calls_no_handler_and_propagates`. The mutation checks below show which tests detect which defect.
- V on the final state:
  - `uv run --locked ruff format --check` -- `39 files already formatted`.
  - `uv run --locked ruff check` -- `All checks passed!`.
  - `uv run --locked pyright` -- `0 errors, 0 warnings, 0 informations`. It also prints `File or directory ".../examples" does not exist`: `pyproject.toml` includes `examples`, which task 12 creates; this change touches neither.
  - `uv run --locked lint-imports` -- `Contracts: 3 kept, 0 broken.` (39 files, 110 dependencies).
  - `uv run --locked pytest` -- `397 passed`, with warnings as errors: the 291 of before, 94 in `tests/test_pipeline.py`, 12 in `tests/test_tracing_config.py`.
  - `git -C /Users/lissdx/dev/ai-engineering/yapypl diff --exit-code -- uv.lock pyproject.toml src/yapypl/_stage src/yapypl/_tracing src/yapypl/_handler src/yapypl/_core` -- exit 0, no output. The same holds with `tests/stubs.py .kiro docs README.md` added to the paths.
  - `git status --short` -- modified: `src/yapypl/__init__.py`, `src/yapypl/_errors.py`, `src/yapypl/_pipeline.py`, `tests/_stage/harness.py`; new: `tests/test_pipeline.py`, `tests/test_tracing_config.py`, this plan.
- Repeated runs: the whole suite 30 times in a row, each as `python -m pytest -q` in the project environment -- 30 passed, 0 failed.
- The eight names, with a one-off script outside the repository, run as `uv run --locked python <script>`: public names of `yapypl` -- `CollectorHandler`, `FeederHandler`, `Message`, `Pipeline`, `PipelineBuildError`, `PipelineRunError`, `ProcessorHandler`, `SplitterHandler` (8); `hasattr(yapypl, "format_span")` -- `False`; `__bases__` of both errors -- `(Exception,)`.
- Mutation checks: each defect was put into `src/yapypl/_pipeline.py`, the two new test files were run, and the defect was removed; afterwards the file was compared with a copy. Each defect made tests fail:
  - buffer size 1 -- the backpressure test, in 30 of 30 runs (repeated on the final tests);
  - the global provider read at import time, not at `run()` -- `test_a_pipeline_built_without_a_provider_uses_the_global_provider_of_the_time_of_run`;
  - no `control.bind(...)` -- 10 tests: five of the six handler-failure cases (not `finish()`, after which no stage is left to stop), the failure during another call, and four failed-run cases in `tests/test_tracing_config.py`;
  - `started` set before the completeness check, and the handler rules checked before the order rules -- the four incomplete-pipeline cases and the six cases of the order of the checks;
  - a rejected processor kept in the pipeline -- the six "changes nothing" cases of a processor;
  - `PipelineRunError` raised without `from failure.cause` -- 8 tests: the six handler-failure cases, the failure during another call, the failed run without an SDK;
  - the collector's stage index one too low, and the duplicate check without the feeder's name -- 36 tests, among them the trace-shape test and the duplicate cases against the feeder's name.
- Manual checks:
  - Requirement 13, production code: the only string literals of the change are the nine members of `BuildErrorText`, each written once in `_pipeline.py`. Every build error goes through `_build_error`, which uses `error_message` and `quoted`. The text of `PipelineRunError` is `failure.description`, taken as it is. `_errors.py` and `__init__.py` hold no string outside docstrings. The buffer size has the name `_NO_BUFFER`.
  - Requirement 13, tests: expected build-error texts come from `BuildErrorText`, `error_message` and `quoted`; the run-error text comes from `StageFailure.description`; span names and attribute keys come from `_tracing`. The one test of the owner writes out the nine texts. Handler names, descriptions, input texts and exception texts are input data, each named once in its file; some values repeat those of other test files, as the stage tests already do (13.8).
  - Boundaries: `_pipeline.py` imports only the published names of `_core`, `_handler`, `_stage` and `_tracing`, `_errors.py` directly (PY-2.8), `anyio` and the OpenTelemetry API. No file under `src/` imports `opentelemetry.sdk` or `tests`.
  - Privacy: the pipeline writes no span itself. Its error texts hold the pipeline name, a handler's role and name, a stage index and a method name, never a message or a result. The privacy test scans the name, attributes, events and status of every span of a successful and of a failed run.
  - `src/yapypl/__init__.py` holds exactly the eight re-exports of design §4.1 without `format_span`.
- Not run, and limits:
  - the thorough review, the tick in `tasks.md` and the commit: left to the parent session, as agreed;
  - the tests cover the asyncio backend only (trio is out of scope);
  - "no new handler call after a failure" is checked through its fixed consequences (no `finish()` unless it is the failed call, no later call in the failed stage, and no call of the collector in the test with two failures), not by time: a call that started just before the failure was recorded is allowed by design §6.1.

**Observed by the implementer after the six patches of review pass 1, 2026-11-30** (the block above describes the state before them):

- Changed: `tests/test_pipeline.py`, `tests/test_tracing_config.py` and one sentence of the `PipelineBuildError` docstring in `src/yapypl/_errors.py`. `src/yapypl/_pipeline.py` is as it was.
  - V1+B1: `test_a_run_cancelled_during_a_feeder_step_ends_the_outer_span_of_the_step_as_cancelled`.
  - V2+B3: the three `spans_without_sdk` assertions and their variable are gone; each of the three tests asserts first that the global provider is a `trace.ProxyTracerProvider`; two tests are now `test_without_an_sdk_provider_a_run_returns_the_same_result` and `test_without_an_sdk_provider_a_failed_run_raises_the_same_error`.
  - B4: `test_the_feeder_rule_is_checked_before_the_rules_of_a_second_feeder`, with a second feeder without name and description, and one with the first feeder's name.
  - B5: `test_a_run_cancelled_during_a_call_that_then_raises_stays_cancelled` and `test_a_run_cancelled_after_a_failure_while_another_call_still_runs_stays_cancelled`. The closure of the existing two-failures test became the helper `a_feeder_step_has_failed`, which the second new test shares; that test's assertions are unchanged.
  - B12b: the sentence now reads "The message states the broken rule, with the name of the pipeline when it has one and, for some rules, the role of the rejected handler, its name or both."
  - E7: the six marker words are made-up tokens of eight consonants; the comment above them says why.
- Run, and only this, as the coordinator asked: `uv run --locked pytest tests/test_pipeline.py tests/test_tracing_config.py` -- 111 passed (99 and 12); the same two files 30 times in a row -- 30 passed, 0 failed; `ruff format --check`, `ruff check` and `pyright` on the three changed files only -- formatted, no finding, 0 errors. The full V was not run in this round.
- The new tests against the defects they are for, each defect put into `src/yapypl/_pipeline.py` and removed again, the file compared with a copy afterwards:
  - `RunControl("anything")`, and the two checks of `add_feeder` swapped -- 3 failed: the new outer-span test and both cases of the new feeder-rule test; nothing else;
  - a caught cancellation turned into `PipelineRunError` when a failure is recorded -- 2 failed: the two new cancellation tests; nothing else.

**Final outcome, parent, 2026-11-30:**

- Task 10 only is implemented, reviewed and verified. After the last patch the parent ran every command of this section: the two new files -- 111 passed; `ruff format --check` -- 39 files already formatted; `ruff check` -- all checks passed; `pyright` -- 0 errors, 0 warnings, 0 informations; `lint-imports` -- 3 contracts kept, 0 broken; `pytest` -- 402 passed (291 before the task, 99 in `tests/test_pipeline.py`, 12 in `tests/test_tracing_config.py`); `git diff --exit-code` of `uv.lock`, `pyproject.toml` and the four lower modules -- exit 0. No required check was left out.
- `tasks.md`: task 10 and 10.1–10.4 are ticked, and nothing else in the file changed (`git diff` of the file shows five changed boxes).
- Requirement 13, boundaries and privacy: checked by the implementer (above) and by the parent on the full text of the three production files. The nine texts of `BuildErrorText` are the only new string literals of the production code; every build error goes through `error_message` and `quoted`; the run-error text is `StageFailure.description`.
- Review: one thorough pass, four lenses, 31 rows in the triage log. Six patches are applied and closed. Three items are deferred to `deferred-work.md` for Yuri. Nothing looped back.
- Not covered by an automated check, as before: Requirement 13 (review only). Pyright still prints that `examples/` does not exist; task 12 creates it.
- Outside the repository: the probe script of row B2 and the implementer's helper scripts are in the session's scratchpad folder. No patch, log or other evidence file was written.
