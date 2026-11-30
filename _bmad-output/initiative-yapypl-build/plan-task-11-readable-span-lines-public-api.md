---
title: 'Task 11: Readable span lines and the full public API'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: 'bff859cf58ae77c82f70d1d0ca5ed7c01abfa8da'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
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

**Problem:** The span formatter is a placeholder and the public API lacks its ninth object. Applications need readable, privacy-preserving console span lines.

**Approach:** Implement task 11 only, following design §4.1 and §7.7, with tests first, one owner for public-name assertions, and production-owned unbuffered-stream settings in tests.

**Success signal:** Task 11.5 passes, coverage of every criterion of Requirements 1–7 and 14 is audited with gaps reported, and task 11 and 11.1–11.5 are ticked.

## Boundaries & Constraints

**Always:** Implementer and reviewers read all seven `context:` files directly in full. Use the existing owners and approved interfaces. Observe new tests failing before implementation; retain existing assertions. Commands run through uv with `--locked`; dependencies remain unchanged. Keep all evidence in this plan. Complete quick review, then the authorized local commit; do not push.

**Never:** Implement tasks 12–13 (examples or README tracing documentation); change previous production behavior, approved design, dependencies or tooling. No project files outside design §3.3; BMad's `_bmad-output/` files are exempt. No separate evidence files. No additional workflow skills.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Call | `HANDLER_ROLE` present | `role`, `handler`, `stage`, `message`, `duration_ms`, in order | No error |
| Finish | Call without message index | Same, without `message` | No error |
| Outer | `PIPELINE_NAME`, no role | `pipeline`, `message`, `duration_ms` | No error |
| Application | Neither identifying attribute | `span`, `duration_ms` | No error |
| Status | Each kind, ERROR / OK / UNSET | Append `status=ERROR` only for ERROR | No exception text shown |
| Timing | Both timestamps / either missing | Milliseconds, three decimals / no duration field | No error |
| Privacy and quoting | Extra application attribute; names with delimiters or controls | Only allowed fields; `log_line` escaping; exactly one terminal line plus `os.linesep` | No data from extra attributes |

</frozen-after-approval>

## Code Map

- `src/yapypl/_tracing/_format.py` — placeholder; owns `LineField`, `DURATION_FORMAT`, `format_span` (design §8.2).
- `src/yapypl/_tracing/_names.py` — `SpanAttribute`; import directly within its module. `_tracing/__init__.py` publishes only the new `format_span` further.
- `src/yapypl/_core/__init__.py` — use published `log_line`; its implementation owns quoting and field joining. Do not duplicate it.
- `src/yapypl/__init__.py` — eight same-name re-exports; add the ninth from `_tracing`.
- `tests/conftest.py` — `span_exporter` and `ProviderAndExporter`; exporter spans and explicit SDK timestamps support deterministic expectations.
- `tests/test_pipeline.py` — remove `PUBLISHED` and its parametrized identity test; retain error-base and all pipeline assertions.
- `src/yapypl/_pipeline.py` — `_NO_BUFFER` is the authoritative constant, unchanged.
- `tests/_stage/harness.py`, `tests/_stage/test_producer_consumer.py` — duplicate `BUFFER_SIZE` declarations. `tests/_stage/test_splitter.py` imports the harness constant; migrate this dependent test too.
- Tests listed by design §11 — audit actual assertions, not filenames alone, for Requirements 1–7 and 14.

## Tasks & Acceptance

**Execution:**

- [x] `tests/_tracing/test_format.py` — write tests for the matrix using fixture-exported spans; check named field values and duration format, `ConsoleSpanExporter` integration, and SDK-free import behavior.
- [x] `tests/test_api.py` — derive the exact public-name set from the nine private-module objects' `__name__`s and check identity; remove the superseded owner/test and unused imports from `tests/test_pipeline.py`.
- [x] Run both new test files and record the missing-implementation failure in this plan.
- [x] `src/yapypl/_tracing/_format.py` — implement design §7.7; SDK `ReadableSpan` only under `TYPE_CHECKING`, API `StatusCode`, owned field names, and `log_line(fields) + os.linesep`. Publish through both package interfaces.
- [x] `tests/_stage/harness.py`, `tests/_stage/test_producer_consumer.py`, `tests/_stage/test_splitter.py` — replace the duplicate constant and its consumers with `_NO_BUFFER`; preserve assertions and verify stage tests before/after.
- [x] Run V; audit each AC of Requirements 1–7 and 14 and record a criterion-to-test map plus any gaps here. Review Requirement 13, boundaries, SDK isolation and privacy.
- [x] Complete quick review; after successful verification tick only task 11 and 11.1–11.5 in `.kiro/specs/build-a-pipeline-library-with/tasks.md`, then make the authorized local commit.

**Acceptance Criteria:**

- Given finished spans covering the matrix, when formatted and exported to a captured console stream, then exact ordered lines, duration precision, optional fields, quoting and line endings match design §7.7.
- Given a fresh import without SDK availability, when `yapypl` is imported, then its nine public objects are available without loading the SDK or configuring an exporter.
- Given the package, when its non-underscore names are enumerated, then they equal the nine private objects' names and each re-export has object identity.
- Given the test streams after ownership consolidation, when existing stage tests run, then their behavior and assertions still pass.
- Given the finished change, when V and the coverage audit run, then all checks pass, each required AC has evidence or an explicit reported gap, dependencies are unchanged, and only task 11 boxes change.

## Implementation Notes

- 2026-11-30: Yuri approved and continued. The plan was re-read unchanged before approval was applied. The implementer completes the tests, implementation, constant consolidation and verification tasks, recording evidence here; the coordinator owns the final quick review, task-box updates and commit. The implementer does not commit or tick the spec boxes. The frozen block is unchanged.
- All diff evidence is read directly from version control, including untracked source files, rather than written to a temporary patch: Yuri explicitly requires all evidence to stay in this plan. Use `uv run --no-cache --locked` when the sandbox cannot access uv's default cache.

## Plan Change Log

## Review Triage Log

### Quick review, pass 1 (2026-11-30)

The context-free quick reviewer read this plan, all seven context files, repository agent instructions, the complete production/test diff and surrounding code. Result: **No findings**. Verdict counts: high 0, medium 0, low 0, false 0, maybe-false 0. No patch or loopback is required; `review_loop_iteration` stays 0. Other lenses were skipped because Yuri selected quick review. The previously recorded coverage limitations remain report items under task 11.5.

## Design Notes

Use attribute presence for classification, in design order. Test duration arithmetic with explicit timestamps; use owner constants in expectations and literals only when testing those constants. Keep the formatter local to `_tracing`; add no module or adapter. The splitter test edit is a mechanical dependency of removing the harness constant. Risk is medium: console privacy, runtime imports and the public namespace are contracts, although execution semantics stay unchanged. Estimated change exceeds 100 lines with tests, selecting the full route.

## Verification

Commands from the repository root (sandbox runs may add uv's `--no-cache`):

- `uv run --locked pytest tests/_tracing/test_format.py tests/test_api.py` — observe failure before implementation and success afterwards.
- `uv run --locked pytest tests/_stage` — pass before and after the constant consolidation.
- `uv run --locked ruff format --check` — formatted.
- `uv run --locked ruff check` — no findings.
- `uv run --locked pyright` — no type errors.
- `uv run --locked lint-imports` — three contracts kept.
- `uv run --locked pytest` — all tests pass.
- `uv run --locked git diff --exit-code -- uv.lock pyproject.toml` — unchanged.

Manual: Requirement 13 ownership/format review and design §11 criterion-level coverage audit; keep intentionally deferred documentation distinct from behavioral coverage. Report any gap without expanding into earlier tasks or task 13.

Observed before changes: `uv run --no-cache --locked pytest` — **402 passed in 1.44s**, CPython 3.14.5. Baseline revision above is the task-11 prompt commit, read directly using `git rev-parse HEAD`; working tree was clean on `main`.

### Initial coverage audit (before implementation)

A read-only subagent read all seven context files and inspected assertions. References below are pre-change line numbers; the final audit must refresh evidence after API-test removal. This is inspection evidence, separate from the 402-test baseline run.

Abbreviations: P = `tests/test_pipeline.py`; H = `tests/_handler/test_handler.py`; TC = `tests/test_tracing_config.py`; S = `tests/_tracing/test_spans.py`; stage names refer to `tests/_stage/test_<name>.py`.

| Criteria | Existing assertion evidence |
|---|---|
| 1.1, 1.7 | P:450, 458; successful named pipelines |
| 1.2 | P:429, all four methods return the same object |
| 1.3–1.5 | P:478, 496, 514, stage-order rejection |
| 1.6 | P:531, 548, 568, names/descriptions/duplicates |
| 1.8–1.10 | P:649, 670, 695, 728, completeness/single-run/minimal pipeline |
| 2.1–2.4 | H:119–183, bases, fields, roles, required arguments |
| 2.5–2.8 | H:215–259; feeder:62,154; processor:109; splitter:63; collector:78 |
| 2.9 | H:203 proves Message inheritance; no direct attribute-access prohibition assertion |
| 2.10 | H:193 and P:795, synchronous handlers |
| 3.1 | P:425 and asyncio fixture |
| 3.2 | P:837 backpressure, P:927 overlapping stages |
| 3.3–3.4 | P:795 worker threads/nonoverlap; processor:279; collector:124 |
| 3.5–3.7 | producer_consumer:75,94,110; P:762,772,837; feeder:62; processor:124,140; splitter:63,116 |
| 3.8–3.9 | P:728; collector:78,201, empty/nonempty finish and exact result |
| 4.1–4.2 | P:883, failure in every role/method; processor:369,470; collector:266,288,315 |
| 4.3–4.4 | P:927; processor:337, wait for running calls and first failure/both spans |
| 4.5 | P:978,1037,1071,1110,1139, cancellation propagation and waiting |
| 4.6 | P:419, direct Exception bases |
| 5.1–5.2 | TC:190 exact span counts/roots inside application span; feeder:93 |
| 5.3 | collector:201; S:445, finish root |
| 6.1–6.2 | feeder:93, outer name/kind/root/index/attributes |
| 6.3 | S:306,325,344,383; producer_consumer:135, W3C carrier/tracestate and separation |
| 6.4 | splitter:63,337, same context and no outer lifecycle changes |
| 6.5–6.6 | feeder:93; processor:170,212; splitter:63,256; collector:164,201; TC:190 |
| 6.7–6.8 | splitter:63; S:536,276; feeder:62,93, parts and exhaustion |
| 6.9–6.10 | processor:170,250; splitter:132; collector:78,201; feeder:154,174; S:467 |
| 6.11 | feeder:174, spans end before send; splitter:337, no re-ending |
| 6.12–6.13 | P:883,1010; S:501; feeder:212,262,320, exceptions and cancelled outer descriptions |
| 7.1–7.2 | S:230; TC:237,255, tracer identity/version/provider timing |
| 7.3 | TC:270,285,305; S:563,581, no-SDK success/failure/context |
| 7.4 | TC:346 scans names/attributes/events/status for data and repr markers |
| 7.5 | S:501 checks exception type/message/stack; documentation gap below |
| 7.6 | TC:326 global identity; no-SDK tests; exporter/I/O limitation below |
| 14.1–14.9 | New task-11 tests pending; final audit required |

Gaps/limitations to report without unrelated changes:

- **2.9:** No test detects an application-message attribute read that emits nothing. This is a coverage gap, not an observed production defect.
- **7.5:** The exception privacy docstring exists in `src/yapypl/_errors.py`, but no test asserts it. The README disclosure belongs to task 13.1 and remains pending.
- **7.6:** Tests establish unchanged provider/propagator and no-op behavior, but do not directly prohibit temporary exporter creation or independent outbound I/O.

### Implementation evidence

- Implementer loaded all seven frontmatter context files directly and in full before editing. Initial working tree contained only this untracked plan.
- Before the stream-constant consolidation: `uv run --no-cache --locked pytest tests/_stage` — **74 passed in 1.05s**.
- Tests were written before the formatter implementation. `uv run --no-cache --locked pytest tests/_tracing/test_format.py tests/test_api.py` — **exit 2, two collection errors in 0.09s**: the placeholder `_format.py` has no `DURATION_FORMAT` (formatter tests) or `format_span` (API tests). This is the observed missing-implementation failure.

- Implemented `_tracing/_format.py` with the assigned `LineField`, `DURATION_FORMAT` and `format_span` owners. The function classifies by attribute presence in design order, converts nanoseconds to three-decimal milliseconds, appends only ERROR status, and delegates the whole line to `_core.log_line` plus `os.linesep`. `ReadableSpan` is imported only under `TYPE_CHECKING`; `StatusCode` is from the API.
- Both package interfaces now re-export `format_span`. `tests/test_api.py` owns the nine-object tuple, derives the exact namespace from each object's `__name__`, and checks identity. The eight superseded identity cases were removed from `tests/test_pipeline.py`; its error-base and pipeline assertions remain intact.
- Both duplicate `BUFFER_SIZE` definitions and the splitter's dependent import were replaced by direct test imports of `_pipeline._NO_BUFFER`. Its production definition and all stage assertions are unchanged.
- After implementation and constant consolidation: `uv run --no-cache --locked pytest tests/_tracing/test_format.py tests/test_api.py tests/_stage` — **114 passed in 1.06s** (30 formatter cases, 10 API cases, 74 unchanged stage cases).
- First lint/type passes identified only new-test line wrapping, splitter import order, and dictionary key/inference annotations. These were corrected; `uv run --no-cache --locked ruff format` reformatted two test files, with 39 unchanged.
- Final V: `uv run --no-cache --locked ruff format --check` — **41 files already formatted**; `uv run --no-cache --locked ruff check` — **all checks passed**; `uv run --no-cache --locked pyright` — **0 errors, 0 warnings, 0 informations**; `uv run --no-cache --locked lint-imports` — **3 contracts kept, 0 broken**, 41 files / 126 dependencies; `uv run --no-cache --locked pytest` — **434 passed in 1.56s**.
- Pyright also prints that `examples/` does not exist. This is the expected task-12 directory, still deferred; its notice does not change the zero-error exit status.
- `uv run --no-cache --locked git diff --exit-code -- uv.lock pyproject.toml` — **exit 0, no diff**. Direct version-control inspection included the tracked diff and `git diff --no-index -- /dev/null` for each new test file; the latter's exit 1 reports the expected added-file differences. No patch/evidence file was created.

### Final criterion-level audit

The implementer inspected the actual test bodies and assertions, including the test functions in all files in design §11. These are post-change line references. P = `tests/test_pipeline.py`; H = `tests/_handler/test_handler.py`; TC = `tests/test_tracing_config.py`; S = `tests/_tracing/test_spans.py`; F = `tests/_tracing/test_format.py`; API = `tests/test_api.py`; stage names mean `tests/_stage/test_<name>.py`.

| Criterion | Assertion evidence and scope |
| --- | --- |
| 1.1 | P:409, 418, 438, 708 construct and successfully run named pipelines. |
| 1.2 | P:409 checks identity for all four builder returns. |
| 1.3 | P:458 rejects a second feeder in each relevant builder state. |
| 1.4 | P:476 rejects each later role before the feeder. |
| 1.5 | P:494 rejects later roles after a collector; P:458 covers another feeder. |
| 1.6 | P:511, 528, 548 check empty names, empty descriptions and duplicates, with owner-built messages. |
| 1.7 | P:430 rejects the empty pipeline name; P:438 distinguishes blank from empty. |
| 1.8 | P:629 checks the incomplete-run error, no exported call, and successful completion afterwards. |
| 1.9 | P:650, 675 check every add method and a second run after completion or while running. |
| 1.10 | P:708 checks feeder-to-collector execution and exact result identity. |
| 2.1 | H:119, 177, 183 check all four bases and their abstract methods; API:29, 36 check publication and identity. |
| 2.2 | H:129, 137 check all three fields' string types and name/description round trips. |
| 2.3 | H:119, 169 check owned roles and reject a supplied role. |
| 2.4 | H:147, 153, 161 check required keyword-only name/description arguments. |
| 2.5 | H:215, 225 check iterator steps and exhaustion; feeder:62, 154 check library consumption and one produce call. |
| 2.6 | H:231 checks one returned message; processor:109 checks the result sent per input. |
| 2.7 | H:237, 243 and splitter:63 check ordered parts and an empty split followed by further input. |
| 2.8 | H:249 checks handle returns None and finish gives the result; collector:78 and P:708 check execution/result identity. |
| 2.9 | H:203 checks Message inheritance; TC:346 checks emitted privacy. **Gap:** no test traps an otherwise silent message-attribute read. |
| 2.10 | H:193 checks plain non-coroutine methods; P:775 observes all handler methods in worker threads. |
| 3.1 | P:405 checks async run; async tests run with the conftest asyncio fixture. |
| 3.2 | P:817 observes unbuffered backpressure; P:907 observes concurrent feeder and processor calls. |
| 3.3 | P:775 checks all recorded thread identities differ from the event loop; feeder:154, processor:157, splitter:132, collector:201 corroborate each role. |
| 3.4 | P:775 checks non-overlapping calls per stage; processor:279 and collector:124 hold one call while checking another cannot enter. |
| 3.5 | producer_consumer:73 and P:817 check that send waits for the receiver. |
| 3.6 | producer_consumer:92, P:742, 752, feeder:62, processor:109 and splitter:63 check ordering, including split parts. |
| 3.7 | producer_consumer:92, 108, feeder:62, processor:124, 140 and splitter:63, 116 check end-of-stream and closure. |
| 3.8 | collector:78 checks finish waits for closure and runs once; P:708 checks the returned object is exactly its result. |
| 3.9 | P:708 and collector:201 include zero-message input and still observe one finish/result. |
| 4.1 | P:863 covers failure in each role/method and no later finish; processor:369 and collector:266, 288, 315 check cancellation prevents further calls. |
| 4.2 | P:863 checks exact PipelineRunError type, owned description and cause identity; processor:470 checks the description's actual words/fields. |
| 4.3 | P:907 keeps another worker running and checks run has not ended before release. |
| 4.4 | P:907 checks first cause/description and both recorded failures; processor:337 checks second-span recording without replacing the first failure. |
| 4.5 | P:958, 1017, 1051, 1090, 1119 check cancellation propagation, worker waiting and absence of finish, including native asyncio cancellation. |
| 4.6 | P:399 checks both error classes have exactly `(Exception,)` as bases. |
| 5.1 | TC:190 and feeder:93 assert exact span counts/kinds of spans, with no run-wide span. |
| 5.2 | TC:190 and feeder:93 check every outer root has its own trace and is independent of a current application span. |
| 5.3 | collector:201 and S:445 check finish has no parent and its own trace, without a message index. |
| 6.1 | feeder:93 and S:243 check outer name, INTERNAL kind, root and call-parent relationship. |
| 6.2 | feeder:93 checks the exact pipeline and zero-based message-index attributes. |
| 6.3 | S:306, 325, 344, 371, 383 check W3C fields, tracestate, context separation and unchanged propagator; producer_consumer:133 checks separate envelope data; P:708 checks message object identity at the handler. |
| 6.4 | splitter:63 checks unchanged carrier/index for every part; splitter:337 checks no outer starts or ends. |
| 6.5 | feeder:93, processor:170, splitter:63, 256, collector:164, 201 and TC:190 check one INTERNAL call per invocation, names and envelope-selected sibling parents, including interleaving. |
| 6.6 | feeder:93, processor:170, 212, splitter:63 and collector:201 assert exact attributes and independent method call counts; finish omits the message index. |
| 6.7 | splitter:63 and S:536 check part counts, including zero. |
| 6.8 | feeder:62, 93 and S:276 check exhaustion flags on both spans, UNSET status and call-before-outer end ordering. |
| 6.9 | feeder:174, processor:250, splitter:132, collector:78 and S:467 check span times surround the call and exclude stream waits. |
| 6.10 | feeder:154, processor:170, splitter:132 and collector:201 check current call-span context in workers; S:487 checks annotation of that span before it ends. |
| 6.11 | feeder:174 checks outer/call end before every send, and feeder:93 checks carrier identity; splitter:337 checks no other outer lifecycle operation during splitting. |
| 6.12 | S:501, P:863 and per-role failure tests check exception recording and ERROR status. |
| 6.13 | feeder:212, 262, 320 and P:990 check failed/cancelled outer spans and the owned descriptions. |
| 7.1 | S:230 and TC:237, 255 assert instrumentation name/version and API-created spans. |
| 7.2 | TC:237 replaces the global getter after construction; TC:255 checks an explicitly supplied provider wins. |
| 7.3 | TC:270, 285, 305 and S:563, 581 compare no-SDK success, failure and no-op contexts; F:248 checks fresh import with the SDK unavailable. |
| 7.4 | TC:346 scans all exported names, attributes, events and statuses for message/part/result/repr markers; F:119, 205 check formatter privacy. |
| 7.5 | S:501 asserts exception type/message/stack evidence. **Gap/deferred work:** the existing PipelineRunError disclosure has no assertion; README tracing disclosure remains task 13.1. |
| 7.6 | TC:326 and S:371 check global provider/propagator identity; F:248 blocks SDK imports and checks silent package import. **Limitation:** no test directly traps temporary exporter construction during a run or arbitrary outbound I/O. |
| 14.1 | F:119 checks exact line plus os.linesep; F:232 passes it to ConsoleSpanExporter and verifies captured output; API:29, 36 check public availability/identity. |
| 14.2 | F:119 covers call and finish field order/index omission; F:143 checks explicit duration conversion and precision. |
| 14.3 | F:119 checks outer pipeline/index/duration fields and order. |
| 14.4 | F:119 checks application span name/duration fields; F:181 proves attribute-presence classification. |
| 14.5 | F:119 crosses all four cases with UNSET, OK and ERROR, adding only ERROR after the other fields. |
| 14.6 | F:119, 159, 181, 205 compare the complete output with the owner's log_line plus os.linesep. |
| 14.7 | F:119 includes application attributes, exception events, handler description and status description while expecting only allowed fields; F:205 checks delimiter/control escaping and exactly one printable terminal line. |
| 14.8 | F:248 imports the package in a fresh process with the SDK blocked and no SDK submodule loaded; dependency diff is empty and runtime imports were inspected. |
| 14.9 | F:248 checks import needs no SDK/exporter and preserves globals; F:232 explicitly creates the exporter in application/test code. The broader runtime exporter/I/O limitation of 7.6 also applies here. |

No production defect was found by this audit. The three previously reported gaps/limitations remain explicit: silent message-attribute reads (2.9), documentation coverage and deferred README disclosure (7.5), and a direct exporter/outbound-I/O prohibition trap (7.6, also relevant to 14.9). They were not expanded into earlier tasks or task 13.

### Ownership, boundary and privacy inspection

- Requirement 13: `_tracing/_format.py` is the approved owner of line-field strings and the duration format. Their only written-out value assertions live in F:100/113; all other expectations use those owners, `SpanAttribute`, `HandlerRole`, `HandlerMethod`, `StatusCode.ERROR.name`, existing span-name functions and `_core.log_line`. Input test data stays local to the test that uses it. Joining and escaping are not reimplemented.
- The existing `_pipeline._NO_BUFFER` remains the one production owner of unbuffered-stream settings; test-only private access is allowed by AD-5/PY-4. `tests/test_api.py` is the sole public-name assertion owner. No new module, adapter or layer was introduced.
- Production changes are limited to the formatter and the two approved same-name exports. `_tracing` imports `_core` through its interface and its own SpanAttribute definition directly. SDK ReadableSpan is under TYPE_CHECKING; the API provides StatusCode. Three architecture contracts pass with type-checking imports included.
- The formatter never iterates over application attributes or reads events, resource data or status descriptions. Only the approved metadata enters `log_line`; the formatter configures no provider/exporter/propagator and performs no output itself.
- No task-12/13 files or spec task boxes were changed. The coordinator still owns quick review, the task-11 checkbox updates and the authorized local commit. All checks started by the implementer finished; no server or watcher was started.

- Handoff checks: `uv run --no-cache --locked git diff --check` passed. `uv run --no-cache --locked git diff --exit-code -- .kiro/specs/build-a-pipeline-library-with/tasks.md src/yapypl/_pipeline.py README.md docs/PROJECT_MAP.md uv.lock pyproject.toml` returned 0 with no diff. Working-tree status contains only the nine planned production/test files and this plan.

### Coordinator verification before quick review

- Read the staged unified production/test diff against the full baseline directly, including both new test files; read this plan in full. No separate diff file was created, honoring Yuri's evidence restriction.
- Reran `uv run --no-cache --locked pytest tests/_tracing/test_format.py tests/test_api.py tests/_stage`: **114 passed in 1.04s**, none skipped or deselected. Reran full V: format **41 files formatted**, lint **all passed**, Pyright **0 errors/warnings/informations** (same deferred examples notice), import-linter **3 kept / 0 broken**, pytest **434 passed in 1.60s**. Baseline-to-current dependency diff remains empty.
- Matrix audit: Call, Finish, Outer, Application and Status are the 12 parametrizations of `test_each_kind_has_only_its_ordered_fields_duration_and_error_status`; Timing is its duration check plus the three explicit nanosecond cases and three missing-timestamp cases; Privacy and quoting are its private-marker exclusions plus six name-escaping cases. All ran in the focused and full suites. Console-exporter and SDK-free-import checks also passed. No matrix row lacks a passing test.

### Final outcome

- Task 11 only is implemented and accepted after one quick review with no findings. The coordinator checked off task 11 and 11.1–11.5 after all required checks and the criterion audit passed; tasks 12–13 are unchanged. No code changed after the coordinator's full verification, so no additional test rerun was needed.
- New production ownership is exactly the assigned `_tracing/_format.py` responsibility: line fields, duration presentation and readable span formatting, consumed through the exported `format_span` by applications/exporters. The test owner of public API assertions is now `tests/test_api.py`. Existing `_core.log_line` and `_pipeline._NO_BUFFER` ownership is preserved. No new layer or module.
- Tests-first failure, focused passes, full V, dependency/scope checks, manual Requirement 13 review, matrix audit and quick review are recorded above. No mandatory check is unrun. Examples and their commands remain outside this task.
- Remaining coverage limits: 2.9 lacks a silent-attribute-read trap; 7.5 lacks a docstring assertion and its README disclosure belongs to task 13; 7.6/14.9 lack a general runtime exporter/outbound-I/O trap. No production defect or open design decision was found. Pyright's missing-examples notice is pre-existing and task 12 owns it.
- All build evidence stays in this plan. The final local commit uses the approved current branch; no push, merge, remote operation or worktree removal is performed.
