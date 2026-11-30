---
title: 'Task 9: The collector stage'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: 'd94a48a3a1b2b6eb8bfc01397e0169aaca91ec73'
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

**Problem:** Task 9's collector stage is a placeholder. The pipeline's terminal stage needs ordered handling and a retained final result, with the approved tracing and cancellation behavior.

**Approach:** Implement design §6.4 through the existing Stage execution path and transport/tracing interfaces; test using task 7's harness.

**Success signal:** Task 9.3 passes, including Requirement 13 review, and task 9 and 9.1–9.3 are ticked.

## Boundaries & Constraints

**Always:** Implementer and reviewers read all seven context files directly and in full. Write tests first and observe failure before implementation. Keep handler execution, failure recording and cleanup with their existing owners. Keep all build evidence in this plan. Thorough review and a final local commit after review are authorized; no push.

**Never:** Implement tasks 10–13, modify dependencies or approved contracts, refactor unrelated code, load another workflow skill, or create separate evidence files. New project files must be listed in design §3.3; BMad's `_bmad-output/` files are exempt.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Ordered collection | Several envelopes, then input closes | Handle each message once in order; finish once after input ends; retain its exact result | No error |
| Empty input | Input closes without messages | No handle call; finish once and retain its result, including a valid None result | No error |
| Cancellation | Scope cancelled before finish can start | No finish call or finish span; consumer closes | Cancellation propagates through Stage.run |
| Handle failure | A handle call raises | No later handle or finish; consumer closes | Existing ERROR span and first StageFailure |
| Finish failure | Finish raises | No successful result; consumer closes | Existing ERROR span and StageFailure with method FINISH and original cause |

</frozen-after-approval>

## Code Map

- `src/yapypl/_stage/_collector.py` — approved placeholder; owns the collector loop and retained result.
- `src/yapypl/_stage/__init__.py` — publish CollectorStage with a same-name alias.
- `src/yapypl/_stage/_stage.py` — reuse `_call` for threads, spans, method counters and failure handling; `run` closes stream ends. Leave unchanged.
- `src/yapypl/_stage/_processor.py` — constructor and envelope-loop conventions; leave unchanged.
- `src/yapypl/_stage/_control.py` — RunControl and StageFailure already own cancellation and failure descriptions.
- `src/yapypl/_handler/__init__.py`, `src/yapypl/_tracing/__init__.py` — reuse CollectorHandler, HandlerMethod, parent_context and root_context through these boundaries.
- `tests/_stage/harness.py` — reuse Harness, StageRun, feeding, bounded waits and span helpers. Add a collector factory exposing its result; `run_stage_over` drains an outgoing stream and is unsuitable here.
- `tests/stubs.py` — reuse StubMessage, ListCollector and RaisingCollector; add observing/blocking collector support only where tests require it.
- `tests/_stage/test_processor.py` — existing shared Stage coverage; preserve its assertions and behavior.

## Tasks & Acceptance

**Execution:**

- [x] `tests/_stage/harness.py`, `tests/stubs.py`, `tests/_stage/test_collector.py` — add minimal collector support and tests for the matrix and acceptance below; run targeted tests and record the expected missing-feature failure.
- [x] `src/yapypl/_stage/_collector.py`, `src/yapypl/_stage/__init__.py` — implement/publish CollectorStage with a consumer and no producer. Handle via `_call(HANDLE, ...)` using each envelope's carrier/index; after input ends checkpoint cancellation, then retain `_call(FINISH, handler.finish, root_context(), None)`.
- [x] `tests/_stage/test_collector.py` and affected tests — prove acceptance, run full V, complete thorough review and resolve in-scope findings without weakening existing assertions.
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` — after verification/review, tick only task 9 and 9.1–9.3; record evidence here and make the authorized local commit.

**Acceptance Criteria:**

- Given handled messages and input still open, when the collector waits for EOF, then finish has not started.
- Given either messages or empty input under a current application span, when finish runs, then its call span has no parent, a distinct trace, no MESSAGE_INDEX, method FINISH and call index zero; all other call attributes match design §7.2.
- Given envelopes whose message indexes differ from call order, when handle runs, then each call's parent/index comes from its envelope and call indexes advance independently of finish; both methods execute in worker threads with their call span current.
- Given cancellation before finish, including cancellation while the last handle is running, when the stage exits, then finish never starts and cleanup occurs; already-running worker calls are allowed to return.
- Given the completed change, when all five V commands and Requirement 13 review finish, then they pass, uv.lock is unchanged and only task 9 is newly completed.

## Implementation Notes

- Yuri approved this plan and continued the build. The implementation subagent implements and verifies; the parent handles the thorough workflow review, checklist completion and authorized final local commit. Keep all evidence in this plan. The user's restriction on additional evidence files overrides the workflow's temporary diff-file instruction: stage and inspect unified diffs directly, without saving a patch or log.
- Parent inspected the complete staged unified diff directly and independently reran the targeted collector suite with `-v` (all 14 cases ran and passed, none skipped) and every V command (37 files formatted, lint clean, zero Pyright diagnostics, all three contracts kept, 289 tests passed). Matrix audit: ordered/empty collection maps to the ListCollector and recording-result tests; cancellation maps to before-run, awaiting-EOF and blocked-final-handle cases; both failure rows map to the parametrized failing-call test. Each covering case ran and passed. No unfinished implementation remains. Review will use the direct unified project diff, excluding this plan, because extra evidence files are forbidden.

## Plan Change Log

## Review Triage Log

### Thorough review, pass 1

All four lenses read the seven approved files directly. Three ran concurrently; intent alignment launched when a slot became free. Edge-case hunter returned no findings; verification-gap returned no gaps. Blind hunter's 20,894-byte project diff yielded a finding floor of five. Verdict counts: high 0, medium 0, low 5, false 3, maybe-false 0.

| ID / lens | Verdict | Route | Evidence and disposition |
|---|---|---|---|
| B1 blind: cancellation during an already-running finish | false | reject | Private result assignment after a shielded call can occur, but the alleged task-9 contract violation does not follow. Task 9.1 forbids starting finish after cancellation; design §6.4 expressly prescribes the implemented direct assignment after the pre-finish checkpoint. Stage.run propagates cancellation when raised, without promising a post-call checkpoint. Requirements 4.5 and design §5.2 assign outward cancellation/result suppression to Pipeline.run's task group in task 10. The edge-case reviewer independently confirmed this distinction on follow-up; do not change the approved algorithm or implement task 10 here. |
| B2 blind: queued input while handle blocks | low | patch | Current blocked-handle cases send only one message. Shared execution tests cover one call at a time, but a collector-loop regression that consumes the next envelope early lacks direct coverage. Add a bounded second pending send and assert backpressure, no overlap, and finish only after both handles. |
| B3 blind: repeated carrier/message index | low | patch | Current collector inputs all have distinct outer contexts. Add repeated-carrier input representing splitter parts; prove every part is collected, call indexes increase independently, and parents/message indexes remain shared. No production defect was found. |
| B4 blind: span duration excludes input waits | low | patch | Finished-span counts do not locate span starts relative to input waits. Add timestamp bounds to the existing EOF-wait test, proving handle spans exclude established receive waits and finish starts after EOF. Existing Stage ownership remains unchanged. |
| B5 blind: failed finish trace attributes | low | patch | Failure tests check ERROR/cause/method but not finish's root/absent message index under an application span. Add those assertions to the existing failure case; the successful-path checks already establish the base metadata. |
| I1 intent: stage surface versus public Pipeline.run | false | reject | The user explicitly authorized only task 9. Stage-level harness tests match that task; public pipeline assembly, run errors and external cancellation integration belong to task 10. The auditor confirms this boundary. |
| I2 intent: task boxes not yet ticked | low | finalization | Correct at the review snapshot: the execution rule requires verification before ticking. Parent will mark task 9 and 9.1–9.3 after review patches and full verification. |
| I3 intent: inspection cannot establish checks ran | false | reject | A diff is not claimed as execution evidence. Parent independently observed all five V commands and all 14 collector cases passing; those observations are recorded above. Requirement 13 was also directly inspected. |

The four independent test corrections are direct patches with no public surface or production changes. No intent gap, bad-plan loopback or deferred issue was found. Re-engage the original implementer for these patches, then rerun full V.

**Patch verification:** The original implementer changed only `tests/_stage/test_collector.py`, adding two cases and strengthening the EOF/failure tests. Its targeted run passed 16 cases. Parent inspected the complete patch directly and reran the targeted suite and full V: all 16 collector cases and 291 total tests passed; formatting, lint and all three import contracts passed. Pyright reported four possibly-unbound diagnostics for `receive_waits` and `eof_closed_at` introduced by the timestamp assertions. The implementer was re-engaged to initialize and narrow these test variables without weakening assertions; final verification remains pending this correction. No production change was made.

**Resolution:** The implementer initialized the list and optional timestamp before the context managers and asserted the timestamp is present before comparison. Parent inspected the correction and reran all five V commands: 37 formatted files, lint clean, zero Pyright diagnostics, three import contracts kept, and 291 tests passed, including all 16 collector cases. All B2–B5 patches are closed, with original assertions preserved. I2 is resolved by task-9-only checklist completion after these checks. No open review finding, deferred item or design decision remains.

## Design Notes

Keep each role's short constructor/loop pattern: D3 assigns separate responsibilities; Stage owns shared execution. No new module or layer. Preserve the collector's generic ResultT for task 10's approved Pipeline.run consumer; storage before success is a private choice, and None is a valid result. Risk is medium: premature finish or incorrect trace parenting violates existing contracts. Investigation estimates 360–560 changed lines including tests, requiring the full route.

**Implementation:** `CollectorStage[ResultT]` retains `result: ResultT` only after the finish call returns successfully, so a valid `None` remains distinct from an unfinished run without widening the result type. Its constructor and loop follow `ProcessorStage`; it supplies only a consumer to `Stage`. The existing Stage owns thread handoff, call spans, method counters, failure recording and cleanup. The harness adds only a generic collector factory and support for the bounded blocking collector; tests use `StageRun` directly instead of draining an outgoing stream. No new owner, module, layer, dependency or contract was introduced.

## Verification

Use README entry points from the repository root. In this sandbox, `uv --cache-dir /private/tmp/yapypl-uv-cache run --locked` changes only uv's cache location.

- `uv run --locked pytest tests/_stage/test_collector.py` — observed failure before implementation, then all collector cases pass.
- `uv run --locked ruff format --check` — all files formatted.
- `uv run --locked ruff check` — no lint findings.
- `uv run --locked pyright` — no type errors.
- `uv run --locked lint-imports` — all three contracts kept.
- `uv run --locked pytest` — full suite passes with warnings treated as failures.

Review Requirement 13, ownership, boundaries, privacy, resource access and task-only scope; inspect unified diffs directly without saving separate evidence files.

**Tests-first evidence (2026-11-30):** After loading all seven context files, added the collector harness factory, observing/blocking stubs and acceptance tests. Before any production implementation, `uv --cache-dir /private/tmp/yapypl-uv-cache run --locked pytest tests/_stage/test_collector.py` exited 2 with the expected collection error: `ImportError: cannot import name 'CollectorStage' from 'yapypl._stage'`. The production file was still the approved docstring-only placeholder. No dependency or contract change was needed.

**Implementation verification (2026-11-30):** The same targeted command passed all 14 collector cases after implementation. Full V was run with `uv --cache-dir /private/tmp/yapypl-uv-cache run --locked`: `ruff format --check` reported 37 files formatted; `ruff check` passed; `pyright` reported 0 errors, 0 warnings and 0 informations; `lint-imports` kept all three contracts; `pytest` passed all 289 tests with warnings treated as errors. The first full V pass identified formatting in two changed test files; `ruff format` corrected those, and all five V commands were rerun successfully. Pyright's existing absent `examples/` notice remains, as examples belong to task 12.

**Implementation inspection:** Inspected the tracked unified diff and the new test file's unified diff directly, without creating evidence files. Requirement 13 passes: handler method/role values and span keys/names use their owners, new test input labels are named, no production string or message format was added or copied. The collector never reads message content, records results in spans or accesses the AnyIO stream API; parent/root contexts come through `_tracing`'s interface. `git diff --check` passed. `git diff --exit-code -- uv.lock src/yapypl/_stage/_stage.py src/yapypl/_stage/_processor.py tests/_stage/test_processor.py .kiro/specs/build-a-pipeline-library-with/tasks.md` exited 0: lockfile, shared Stage/processor code and existing processor assertions are unchanged, and no later task was ticked. All started checks finished; no server or watcher was started. Parent-owned thorough review, checklist completion and local commit remain pending.

**Baseline observed:** Clean main at the task-9 prompt commit recorded above. All five V commands passed before edits: 36 files formatted, lint clean, zero Pyright diagnostics, three import contracts kept, and 275 tests passed on CPython 3.14.5. Pyright prints the existing absent `examples/` notice; examples belong to task 12. No unresolved design decision or new out-of-scope problem was found. Implementation, final checks, review and commit remain pending plan approval.

**Final outcome:** Task 9 only is implemented and verified. All five full V commands passed after the final review correction: Ruff format reports 37 files, lint has no findings, Pyright has zero diagnostics, import-linter keeps all three contracts, and pytest passes 291 tests on CPython 3.14.5. All 16 collector cases ran; the initial missing-export ImportError supplies the observed test-first failure. No required check was omitted. The existing absent `examples/` notice is outside scope (task 12); public Pipeline.run integration is deliberately left to task 10. Requirement 13, ownership, cohesion, module boundaries, privacy and resource access passed direct inspection. `_collector.py` implements its already-assigned responsibility for ordered collection and retained results, consumed by the future Pipeline.run; no new module, layer or shared owner was introduced. The lockfile, dependency configuration, shared Stage, processor code and processor tests still match the baseline. Only task 9 and 9.1–9.3 are newly ticked. All review findings are closed, nothing is deferred, no decision is open, and no check remains running. The final authorized local commit records this built plan and the task-only changes without pushing.
