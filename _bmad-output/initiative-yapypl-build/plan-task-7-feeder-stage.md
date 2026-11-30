---
title: 'Task 7: The feeder stage'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: '24d2e495d56fb6c2c3dc070791e21344c3d5e349'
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

**Problem:** The feeder stage is a placeholder; messages cannot yet originate with their own traces.

**Approach:** Implement task 7 only: extract the shared stage test harness, write failing feeder tests, implement design §6.3 and publish `FeederStage`. Success signal: task 7.4 passes and the task 7 boxes are ticked.

## Boundaries & Constraints

**Always:** Read all seven context files directly and in full; their approved rules and design govern this plan. Preserve the processor tests' assertions. Keep handler execution in `Stage._call`, transport behind `Producer`/`Consumer`, and tracing through `_tracing`'s published operations. Keep `END` and `mark_exhausted_step` in `_feeder.py`. Reuse the existing stop-description owner. Run commands through uv with `--locked`; do not change dependencies. Record red/green evidence and review Requirement 13. Subagents are authorized. Local commits only after review; keep the extraction separate from behavior changes as implementation rule 5 requires. BMad artifacts under `_bmad-output/` are exempt from design §3.3.

**Never:** Implement tasks 8–13 (splitter, collector, pipeline/errors, formatter, examples, documentation). Alter approved contracts, weaken checks or assertions, add a production layer, or refactor unrelated code. Do not change the base, processor, control, transport, tracing, root API, steering files, dependency files, or design. Do not push, merge, or remove a worktree.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|---------------|----------------------------|----------------|
| Messages | finite iterator; application span current | ordered envelopes indexed from zero; each carries its own root outer-span context; outer ends UNSET before send; call is its child | none |
| First call | non-generator `produce()` returns an iterator | `produce()` executes once in a worker thread inside the first call span; iteration stays inside per-step calls | none |
| Exhaustion | empty or completed iterator | final call and outer marked exhausted; outer ends UNSET; producer closes | none |
| Failure | `produce()` or an iterator step raises | call records exception; outer ends ERROR with existing failure description; producer closes | base records failure, cancels bound scope, returns |
| Cancellation | scope cancelled while step blocks | wait for worker; discard result; outer ends ERROR with cancelled description; no further call or send | cancellation propagates through stage.run |

</frozen-after-approval>

## Code Map

- `src/yapypl/_stage/_feeder.py` — placeholder; implement §6.3 here. `src/yapypl/_stage/__init__.py` adds only the same-name `FeederStage` export.
- `src/yapypl/_stage/_stage.py` — reuse protected handler, tracer, pipeline name, control and `_call`; `run()` already closes ends and catches `HandlerFailedError`. Pass `consumer=None` and the producer explicitly.
- `src/yapypl/_stage/_control.py` — reuse `RunControl.stop_description()`; no duplicated failure/cancellation text.
- `src/yapypl/_tracing/__init__.py` — publishes outer-span operations, `context_of`, `carrier_of`, `mark_feeder_exhausted`, and span names/attributes for tests.
- `tests/_stage/test_processor.py` — current `Harness`, `StageRun`, stream fixture, feed/run helpers, waiting and span readers become shared support in the approved `tests/_stage/harness.py`. Retain processor-specific assertions and owner-text tests.
- `tests/stubs.py` — reuse `ListFeeder`, `RaisingFeeder`, `BlockingFeeder`, `StubMessage`; add only feeder observation/failure stubs needed to distinguish `produce()` from generator advancement. Keep handlers here. If added, register them in `tests/_handler/test_handler.py`'s existing stub cases.
- `tests/conftest.py` — reuse asyncio backend and local provider/exporter fixture unchanged. Both new test files are already listed in the project map; no map edit is needed.

## Tasks & Acceptance

**Execution:**
- [x] `tests/_stage/harness.py`, `tests/_stage/test_processor.py` — 7.1: move shared support, preserve assertions and verify the 27 processor tests before and after extraction.
- [x] `tests/_stage/test_feeder.py`, `tests/stubs.py`, if needed `tests/_handler/test_handler.py` — 7.2: cover the matrix and every task 7.2 bullet using the harness; observe failure before feeder implementation.
- [x] `src/yapypl/_stage/_feeder.py`, `src/yapypl/_stage/__init__.py` — 7.3: implement iterator ownership, sentinel, exhaustion annotation and loop exactly within §6.3; publish the stage.
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` — 7.4: run V and thorough review; tick only task 7 and 7.1–7.4 after they pass.

**Acceptance Criteria:**
- Given the extracted harness, when processor tests run, then all 27 pass with their existing assertions unchanged.
- Given feeder tests and the placeholder, when pytest runs, then it fails for missing feeder behavior; after implementation, all matrix cases pass.
- Given a completed feeder run, when exported spans are inspected, then there are exactly one outer and one call per step, including exhaustion, with specified attributes, parents and timing, and no run-wide span.
- Given the final changes, when V runs, then every command exits zero, all existing tests pass, all three boundary contracts are kept, and only task 7 boxes change.

## Implementation Notes

- Yuri approved this plan and continued on 2026-11-30. The orchestrating session runs the workflow review and makes the local commits afterward; the implementer leaves work uncommitted. Preserve an extraction-only patch under `_bmad-output/` before adding feeder behavior so the final commits can separate the authorized refactor from the feature.
- Implementer observed 27 processor tests passing before/after extraction, with AST-identical test functions. Feeder red: collection exited 2 for missing `FeederStage`; green: 13 feeder cases passed. Details and matrix mapping: [verification evidence](task-7-verification.txt).
- Orchestrator read the complete unified diff and independently ran V on 2026-11-30: Ruff formatting (35 files), lint, Pyright (zero errors), import-linter (three contracts kept), and pytest (265 passed), all exit 0. The focused verbose run passed all 27 processor and 13 feeder cases; inspection confirmed coverage of every matrix row. Pyright's existing missing `examples/` note is outside task 7 (task 12).

- After review, the same implementer applied BH4/BH7/BH9 only in feeder tests. Orchestrator read the patch and reran V: 35 formatted files, lint passed, zero Pyright errors, three boundary contracts kept, and 267 tests passed (15 feeder, 27 processor). All commands exited 0; git diff --check passed. Requirement 13 review found no new meaningful production strings or copied message formats. Task 7 and 7.1–7.4 were then ticked; other task boxes and protected files remained unchanged. Three follow-ups are recorded in deferred-work.md; none changes the accepted task 7 contract.

- After completed review and verification, the extraction was committed separately as `563ed409e5be1f43ed7ed02e8fcfdd1fbb20a101` (shared stage test harness). The feeder changes and completion evidence form the subsequent local commit. No remote operations were performed.

## Plan Change Log

## Review Triage Log

### Pass 1 — thorough review, 2026-11-30

All four lenses read the seven governing files directly. The agent limit allowed three simultaneous reviewers; intent-alignment launched when edge-case-hunter finished. Edge-case-hunter reported `[]`; verification-gap reported no gaps. Blind-hunter's required floor was ten findings, including proposed coverage improvements. Verdicts below precede grouping: 0 high, 0 medium, 10 low, 5 false, 1 maybe-false. No loopback is needed; three direct test patches, standard completion bookkeeping, and three deferred follow-ups remain.

| ID | Lens / claim | Verdict | Route | Evidence and disposition |
| --- | --- | --- | --- | --- |
| BH1 | Previous message retained during next feeder call violates memory bound | maybe-false | defer (medium, unverified) | `step` and `envelope` alias the previous message; retention is bounded, but a literal per-stage reading of the nonfunctional memory requirement may exclude that reference when no send is pending. Design §6.3 prescribes this loop and the existing processor has analogous retention. Independent edge-case follow-up agreed this is a requirement/design ambiguity. Clarify the memory allowance; strict enforcement involves at least two production implementations and implementation rule 3. No behavioral correction is assumed. |
| BH2 | Suspended generator has no deterministic cleanup on cancellation | low | defer | `_iterator` remains referenced after cancellation. Design §6.3 and `Iterator` promise no close operation; §6.1 closes only stream ends. This is a pre-existing lifecycle-policy omission, not a deviation from the approved feeder algorithm. A decision must define optional cleanup, thread context and cleanup-error handling before adding it. |
| BH3 | Own-scope cancellation does not prove external pipeline cancellation | low | reject | The current test observes cancellation escape production `Stage.run`, then rethrows it in the harness. That proves task 7.2's stage boundary. Enclosing-scope/public `Pipeline.run` cancellation is task 10.1, explicitly outside this task; adding a separate wrapper integration scenario is more than a direct correction. |
| BH4 | No blocked feeder cancelled by another recorded failure | low | patch | The code calls the correct existing description owner, but its feeder-specific integration with a nonempty control is unasserted. Parameterize the existing blocked-step cases to record a prior `StageFailure`, verify its retention and outer description, and discard the step result. |
| BH5 | No second failing feeder after another recorded failure | low | reject | Existing processor tests exercise `_call` recording a second call exception without replacing control; feeder failures separately exercise the outer's use of `stop_description`. The proposed additional combination needs a new blocking/raising stub and scenario, without a demonstrated production failure. Low residual coverage risk; no speculative expansion. |
| BH6 | Cancellation not exercised on a later iterator step | low | reject | Later indexes/outer status are covered by normal/failing-step tests, and cancellation handling has no index-specific branch. Testing the extra combination requires new selected-step blocking behavior; low residual coverage risk without a demonstrated failure. |
| BH7 | Empty cancelled step does not assert exhausted call marker | low | patch | Add the direct assertion: after worker END, call is marked exhausted even though cancellation fails the outer without marking it. Existing empty/nonempty cases already establish this scenario. |
| BH8 | Exception checker accepts expected values under arbitrary keys | low | defer | Verified in unchanged extracted `records_exception`: it checks one event and type/message/traceback values, not event name/keys. The weakness predates task 7; `_tracing` still delegates event generation to the SDK. A follow-up can strengthen the authoritative exception tests using an agreed source for standard keys, preserving the extraction requirement here. |
| BH9 | Backpressure check could observe before a prefetch task starts | low | patch | Add `wait_all_tasks_blocked()` before checking the step count, with receiver still blocked. This is a direct strengthening of the existing scenario, not a new production scheduling change. |
| BH10 | No equality-hostile message sentinel test | low | reject | Production uses `step is END` in both branches, never equality, and delivery tests already assert message identity. The proposed mutation defense needs another message stub/scenario for no observed failure; low residual coverage risk. |
| IA1 | Internal publication differs from public application API | false | reject | `_stage` publication is exactly task 7.3 and design §3.1; requirements 8.6–8.7 keep stages out of top-level `yapypl`. |
| IA2 | Stage tests do not exercise a complete pipeline | false | reject | Explicit intent is task 7 only; integration and pipeline errors are task 10. Stage tests are the accepted surface. |
| IA3 | Stage cancellation evidence is not application cancellation evidence | false | reject | The auditor correctly describes different surfaces, not a deviation: task 7 checks the stage, task 10 checks `Pipeline.run`. See BH3. |
| IA4 | Diff cannot independently prove red/green execution history | false | reject | No runtime defect claimed. Implementer recorded the required red import failure; orchestrator independently ran and observed all V commands and the verbose matrix tests passing. Test-first execution is recorded as implementer evidence, not inferred from diff contents. |
| IA5 | Task ledger still unchecked in review snapshot | low | patch (completion) | Deliberate sequencing: task 7.4 requires review before boxes are ticked. Orchestrator will tick only task 7 after review patches and V pass. No code defect or plan-loopback cause. |
| IA6 | One trace per step includes exhaustion | false | reject | This matches design §6.3 and task 7.2 explicitly; there is no extra run-wide span. |

## Design Notes

Extract the approved shared harness rather than copy it; generalize only what the feeder concretely needs. Keep processor-specific data/assertions local where practical. Leave duplication outside these stage tests alone. The loop calls the existing worker wrapper, checks cancellation after return, and ends the outer span before sending. Base cleanup supplies producer closure, including exhaustion. No new production owner or layer is needed.

## Verification

- `uv run --locked pytest tests/_stage/test_processor.py` — 27 pass before/after extraction.
- `uv run --locked pytest tests/_stage/test_feeder.py` — observed red before implementation, green afterward.
- `uv run --locked ruff format --check`
- `uv run --locked ruff check`
- `uv run --locked pyright`
- `uv run --locked lint-imports`
- `uv run --locked pytest`

The last five are V; each must pass on the final reviewed tree. `--no-cache` may be added to avoid the sandbox-inaccessible uv cache. Review strings/formats, boundaries, span timing and cancellation qualitatively; inspect the diff for unchanged processor assertions, lockfile and other task boxes. Report checks' limits and any outside-task problems. Commit reviewed extraction and behavior separately at the end, without pushing.
