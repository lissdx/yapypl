---
title: 'Task 8: The splitter stage'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: 'f444ac6d0b634eaaf995f839ac096bbfde09f524'
route: full
route_source: auto
risk: medium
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

**Problem:** Task 8's splitter stage is a placeholder. Messages cannot yet be split into ordered parts while preserving their trace identity.

**Approach:** Implement design §6.4 using the existing stage base, envelope, transport wrappers and tracing interface; test through task 7's harness.

**Success signal:** Task 8.3 passes, including Requirement 13 review, and only task 8's remaining boxes are ticked.

## Boundaries & Constraints

**Always:** Read all seven `context` files directly. Write tests first and observe their failure before implementation. Keep tuple materialization inside the worker call span. Preserve carrier and message index, and delegate calls/failures/closure to the existing owners. Record all build evidence in this plan. Thorough review and a final local commit are authorized; no push.

**Never:** Implement tasks 9–13, change dependencies or approved contracts, refactor unrelated code, introduce another workflow skill, or create additional evidence files. New project files must be listed in design §3.3; BMad's `_bmad-output/` artifacts are exempt.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Split | Sequence of several parts | Send in returned order with original carrier/index; annotate exact count | No error |
| Drop | Empty returned sequence | Send nothing; annotate zero; continue receiving | No error |
| End | Closed input, including no messages | Close both stream ends; no extra call | Existing base cleanup |
| Failure | Handler or sequence materialization raises | No parts from failed call; ERROR span and first StageFailure | Existing cancellation and cleanup |

</frozen-after-approval>

## Code Map

- `src/yapypl/_stage/_splitter.py` — approved placeholder and sole owner of the splitter loop.
- `src/yapypl/_stage/_processor.py` — constructor and loop conventions to follow; leave unchanged.
- `src/yapypl/_stage/_stage.py` — reuse `_call` for execution/tracing/failures and `run` for cleanup, unchanged.
- `src/yapypl/_stage/_envelope.py` — `with_message` preserves carrier identity and message index.
- `src/yapypl/_stage/__init__.py` — publish `SplitterStage` through a same-name alias.
- `src/yapypl/_handler/__init__.py`, `src/yapypl/_tracing/__init__.py` — publish the handler and tracing contracts to reuse.
- `tests/_stage/harness.py` — reuse `Harness`, `StageRun`, `run_stage_over` and observation helpers; add splitter construction.
- `tests/stubs.py` — reuse `StubMessage`, `WordSplitter`, `RaisingSplitter`; any additional observing handler/sequence belongs here.
- `tests/_stage/test_processor.py` — shared-base coverage; preserve unchanged.

## Tasks & Acceptance

**Execution:**

- [x] `tests/_stage/harness.py`, `tests/stubs.py`, `tests/_stage/test_splitter.py` — add minimal splitter support and tests for the matrix, tuple materialization, call metadata and outer lifetime; run targeted tests and record the expected failure.
- [x] `src/yapypl/_stage/_splitter.py`, `src/yapypl/_stage/__init__.py` — implement/publish the stage; use a callback that returns `tuple(handler.handle(message))` through `_call`, with `mark_splitter_parts`; send using `with_message`.
- [x] `tests/_stage/test_splitter.py` and all affected tests — prove acceptance below and run full V; complete thorough review and resolve in-scope findings.
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` — tick task 8 and 8.1–8.3 only after verification; record results here, then make the authorized local commit.

**Acceptance Criteria:**

- Given a sequence that records iteration, when it is materialized, then both handling and iteration occur off the event-loop thread inside the same current call span, which ends before a blocked send completes.
- Given alternating envelopes belonging to two feeder-message contexts and an unrelated current application span, when they are split and their parts processed, then all call parents match the relevant outer span, with sibling calls and independent call indexes.
- Given outer spans prepared by the test, when splitting completes, then no additional outer span exists and the splitter has not ended any open outer span or re-ended an already finished one.
- Given the completed change, when all five V commands and the Requirement 13 review finish, then they pass, the lockfile is unchanged and task 8 alone is marked complete.

## Implementation Notes

- Yuri approved this plan and continued the build. The implementation subagent implements and verifies, then returns its report; the parent completes the workflow's thorough review, task-box updates and final commit. Keep evidence here. Per Yuri's explicit restriction, inspect the unified diff directly rather than writing a separate diff/patch/log file.

## Plan Change Log

## Review Triage Log

### Thorough review, pass 1

All four lenses read the seven approved files directly. Three ran concurrently; intent alignment started when a slot became free. Edge-case hunter returned no findings, and verification-gap returned no gaps. Blind hunter computed its required floor as 5 from a 20,104-byte project diff. Counts across the eight observations below: high 0, medium 0, low 5, false 3, maybe-false 0.

| ID / lens | Verdict | Route | Evidence and disposition |
|---|---|---|---|
| B1 blind: partial-delivery cancellation test | low | patch | Existing processor cancellation tests cover the shared base but cannot exercise cancelling between two splitter sends. The new test only drains all parts; add a focused assertion that cancellation after the first part discards the remainder and closes both ends. No production defect was identified. |
| B2 blind: next input under backpressure | low | patch | The blocked-send test closes input after one envelope, so it does not prove that the next splitter call waits for the earlier split to drain. Combine this with B1 using a queued second input and existing recording stubs. |
| B3 blind: output message identity | low | patch | Equality assertions permit unnoticed copying of opaque returned messages. The recording splitter already supplies known objects, so add direct identity assertions without new helpers or production changes. |
| B4 blind: tuple/indexed Sequence coverage | false | reject | The successful observing list subclass is a valid Sequence and its custom iteration is exercised inside the worker span. `_parts` uses only Python's `tuple(...)`, with no list-specific method or type branch. Extra tuple/indexing cases would test built-in iteration alternatives, not an uncovered library behavior. |
| B5 blind: integration cancellation scope | low | patch | The two-stage test binds RunControl to the splitter-only scope via StageRun while its processor runs beside it. The success assertions still hold, but a future failure in that fixture would not cancel both tasks as the design specifies. Directly bind control to the enclosing task-group scope. |
| I1 intent: internal stage versus public pipeline surface | false | reject | Task 8 expressly requires the private stage and harness. Public pipeline assembly belongs to task 10, excluded by Yuri's task-8-only intent. The auditor found no material surface mismatch for the governing reading. |
| I2 intent: task boxes still unchecked | low | patch / finalization | Correct at the review snapshot: the explicit execution rule keeps them unchecked until verification and review finish. Parent will tick only task 8 and 8.1–8.3 after closing this pass. |
| I3 intent: diff alone cannot prove checks/review | false | reject | No claim that a diff proves execution is needed. The parent independently observed all five V commands passing and directly reviewed Requirement 13; outcomes are recorded in this plan. The auditor's inspection-only limit is not an implementation defect. |

B1/B2 share the missing partial-send scenario and are grouped into one small test addition. B3 and B5 are independent direct test corrections. Re-engage the original implementer for these test-only patches; parent then runs full verification. No intent gap, bad-plan loopback, deferred item, or production defect was found.

**Resolution:** The original implementer added one bounded partial-delivery test proving queued-input backpressure, no second handler call, cancellation discarding pending parts, and stream closure; added part-identity assertions; and bound the integration test to its task-group scope. All original assertions remain. Parent inspection accepted these direct patches. Parent full verification caught `reportPossiblyUnboundVariable` for the new test's `remaining`; the implementer initialized it before the context managers and reran all 8 splitter cases successfully. Parent then reran every V command successfully. I2 is resolved by the task-8-only checklist changes after review and verification; all other review entries are closed as recorded. Nothing was deferred.

## Design Notes

Keep `ProcessorStage`'s constructor/loop pattern: D3 assigns separate reasons to change; `Stage` owns shared execution. No new module or layer. Risk is medium: wrong output order or trace parents violate the pipeline contract.

## Verification

**Review patch follow-up:** Parent verification identified Pyright's possibly-unbound warning for the partial-split test's `remaining` variable. Added `remaining: list[Envelope] = []` before the context managers, preserving output collection and all assertions. Reran only `uv --cache-dir /private/tmp/yapypl-uv-cache run --locked pytest tests/_stage/test_splitter.py`: all 8 tests passed in 0.29 seconds. Full verification stays with the parent.

Commands run from the repository root. In this sandbox, prefix commands with `uv --cache-dir /private/tmp/yapypl-uv-cache run --locked` instead of `uv run --locked`; only the cache location differs.

- `uv run --locked pytest tests/_stage/test_splitter.py` — first fail for missing splitter behavior, then pass.
- `uv run --locked ruff format --check`
- `uv run --locked ruff check`
- `uv run --locked pyright`
- `uv run --locked lint-imports`
- `uv run --locked pytest`

Review Requirement 13, ownership, boundaries, privacy and task-only scope; record outcomes here.

**Baseline evidence:** Clean `main` at the baseline revision above (task-8 prompt commit). Before changes, all five V commands passed: Ruff reported 35 formatted files and no lint findings; Pyright reported zero errors/warnings; import-linter kept all three contracts; pytest passed 267 tests on CPython 3.14.5. Pyright also noted the absent `examples/` directory, which belongs to task 12 and is outside this build. No dependency changes or unresolved design decisions were found.

**Implementation evidence:** Read all seven frontmatter context files directly before editing, then inspected the shared stage, processor, envelope, tracing interfaces, harness and stubs. Added splitter harness construction and observing stubs, and wrote seven splitter cases before implementation. `uv --cache-dir /private/tmp/yapypl-uv-cache run --locked pytest tests/_stage/test_splitter.py` exited 2 with the expected collection failure: `ImportError: cannot import name 'SplitterStage' from 'yapypl._stage'`. The production splitter was still its docstring-only placeholder and the public stage alias was absent at this point.

**Implementation outcome:** `SplitterStage` follows the processor constructor/loop pattern, supplies `_parts` as the callback to `Stage._call`, materializes `tuple(self._handler.handle(message))` inside that callback, annotates through `mark_splitter_parts`, and sends ordered parts with `Envelope.with_message`. No new module or layer was added; the approved `_splitter.py` now owns its splitter loop. Shared execution, failures, transport and cleanup retain their existing owners.

**Observed verification after implementation:** Every command used the cache prefix documented above and finished normally. The targeted splitter command passed all 7 cases, including handler and materialization failures. The final full V run passed: Ruff format reported 36 files already formatted; Ruff lint reported no findings; Pyright reported 0 errors, 0 warnings and 0 informations; import-linter kept all 3 contracts (36 files, 74 dependencies); pytest passed 274 tests on CPython 3.14.5 in 0.85 seconds. Pyright still prints the baseline notice that `examples/` does not exist. Intermediate checking found one overlong test assertion, fixed by the documented Ruff formatter. A final test-strengthening pass added a spy on span starts to detect even an unended extra span; its first assertion assumed positional SDK arguments and failed, then was corrected to assert the total start count. The targeted tests and all five V commands passed again after that correction.

**Acceptance evidence:** Tests assert ordered multi-part output and carrier object identity, an empty split followed by another received message, exact call metadata/part counts, no call on empty closed input, and both stream ends closing. An observing sequence proves handling and materialization happen in the same worker thread/current call span; that span is already finished while the first unbuffered send waits. Alternating envelopes for two outer contexts run through a splitter and processor under an unrelated application span, with each role's independent call indexes and every call parent matching its envelope. Prepared open/ended outer spans are spied on: neither is ended by the splitter, only the expected call spans start, and no additional outer span is exported. Handler/iteration failures produce no partial output, retain the exact cause in `StageFailure`, cancel the run scope, and leave an ERROR call span with the exception event.

**Implementation inspection:** Inspected the unified diffs directly, including `git diff --no-index -- /dev/null tests/_stage/test_splitter.py`; no diff/patch/log artifact was written. Requirement 13 passes this inspection: production code adds no meaningful string literals or library messages and reuses `HandlerMethod` and the tracing owner; tests use named roles, attributes and span-name formatters, with local names for test metadata and permitted input data. Ownership and boundary inspection found no cross-module private imports in production, no direct stream API usage in the splitter, no outer-span lifetime operation, no message-content read or telemetry of return values. `git diff --exit-code` confirmed `uv.lock`, `pyproject.toml`, the stage base, processor implementation/tests and task checklist were unchanged; `git diff --check` passed. No unresolved implementation decision or new out-of-scope problem was found. The parent retains the planned thorough review, task-box updates and authorized local commit; those execution boxes remain open until that work finishes. No check, server or watcher remains running.

**Parent verification and matrix audit:** Read the entire staged unified diff directly, including the new test and plan. Independently reran the targeted command with `-v` (all 7 cases passed, none skipped) and all five V commands (36 files formatted, lint clean, zero Pyright diagnostics, 3 contracts kept, 274 tests passed). The matrix rows map to the ordered/drop test, the empty-input/closure test, and both parameter values of the failed-split test; each ran and passed. No unfinished implementation remains. The user forbids extra evidence files, so reviewers receive a command to read the unified project diff directly, excluding this plan; only the edge-case lens reads the plan as claims, after its independent tracing. All reviewers must read the seven approved context files directly.

**Review patch evidence (B1/B2/B3/B5):** Changed only `tests/_stage/test_splitter.py` plus this evidence. Added one bounded partial-delivery test: receive the first part, leave the next send blocked, queue a second input, verify that its send and handler call wait, cancel the splitter, then verify no remaining part or second call and both ends closed. The feeding task consumes the expected `BrokenResourceError` when the cancelled stage closes its consumer and closes its producer in `finally`; the task group and existing deadline bound cleanup. Added direct identity assertions for every known `PARTS` object in the successful recording-splitter case. Bound the integration test's `RunControl` to the enclosing task-group scope before starting either stage, preserving the existing success assertions. Applied Ruff formatting only to that test file, inspected its unified diff directly, and ran only `uv --cache-dir /private/tmp/yapypl-uv-cache run --locked pytest tests/_stage/test_splitter.py`: all 8 tests passed in 0.31 seconds. No production change or wider test run was made; full verification remains with the parent. All started commands finished.

**Final parent verification:** After the initialized-variable correction, all five full V commands (using the documented cache prefix) passed: `ruff format --check` reported 36 files already formatted; `ruff check` passed; `pyright` reported 0 errors/warnings/informations; `lint-imports` kept all 3 contracts; `pytest` passed 275 tests in 0.97 seconds, including all 8 splitter cases. No required check was omitted. The initial test-first ImportError and subsequent passing cases provide the feature's before/after evidence; the review patches needed no production fix. The unchanged `examples/` notice remains outside task 8. Direct inspection accepted the final test diff, Requirement 13 and ownership/boundary/resource access; no new module, layer, shared owner, dependency, or plan decision was introduced. `git diff --exit-code` confirmed the lockfile, dependency configuration, shared Stage, processor and processor tests still match the baseline. Task 8 and 8.1–8.3 were then ticked; all other task boxes were preserved. Build complete, with no open decision, deferred finding or unfinished check; the final local commit records this built plan and the task-only diff, without pushing.
