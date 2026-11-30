---
title: 'Task 13: tracing and examples documentation'
type: chore
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: 'e5cc598e1828c31702435cf057e711de8f3938d7'
route: oneshot
route_source: auto
risk: low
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

**Problem:** The README lacks task 13's tracing explanation and ordered introduction to the existing examples.

**Approach:** Add only the Tracing and Examples sections required by design §13. Explain one trace per feeder message, the short outer span and sibling call spans, exhaustion, the separate root for `finish()`, all ten attributes from §7.2, application-owned SDK wiring with public `format_span`, and the exception-message privacy caveat. List the three examples in learning order, with full run commands and one line describing each learning step. Verify task 13.3, run quick review, tick only task 13 and 13.1–13.3, and make the authorized local commit without pushing.

**Success signal:** Given the completed README, when a reader follows its setup, verification, and example commands, then every design §10.6 operation exits 0 and the examples print their documented results and readable spans. Given the approved tracing contract, when the README is reviewed against it, then its span relationships, attribute meanings, setup, and privacy statement agree. Task 13's four boxes are checked only after verification passes.

Implementer and reviewers read all seven `context:` files directly and fully. No production code, tests, examples, dependencies, new project locations, or other tasks change. Keep all build evidence in this plan; no patch/log/evidence files. BMad files in `_bmad-output/` are exempt from design §3.3. Use uv with the pinned lock for project commands. No new owner, layer, module, shared format, or test infrastructure is needed.

</frozen-after-approval>

## Implementation Notes

- Selected oneshot automatically: approximately 85 added README lines and four checkbox updates, with no runtime change. Risk is low because the change documents existing behavior. The initial working tree is clean on `main`, whose recent history contains task 12 and the task 13 prompt.
- Investigation read all seven approved files and delegated an independent read-only source check. `README.md` already owns the complete Development/Checks command set and platform note; preserve those. `docs/PROJECT_MAP.md` already lists every example; no place changes.
- Source references for implementation/review: `src/yapypl/_tracing/_names.py` owns ten attribute names; `_spans.py` owns explicit root contexts and call spans; `_format.py` omits application attributes. `src/yapypl/_stage/_feeder.py` ends the outer span before sending and marks the additional exhaustion step; `_collector.py` roots `finish()` without a message index. `src/yapypl/_pipeline.py` selects the supplied provider or global provider at run start. These files remain unchanged.
- Reuse the SDK wiring shown in all three `examples/*.py`: application sets an SDK provider with `SimpleSpanProcessor(ConsoleSpanExporter(formatter=format_span))`, then builds a pipeline using the global provider and shuts down its provider after running. README snippet uses only public yapypl imports. Explain passing `tracer_provider` as the alternative without a second snippet.
- Distinguish per-stage/per-method call index from feeder message index. A split retains its input trace; all handler calls for one input are siblings under the already-ended outer span. Exhaustion adds an outer/call pair with no message, while `finish()` has its own root trace. Application attributes, including `example.order.id`, remain on spans but are absent from formatted console lines.
- Implementation added 71 README lines, with all ten attribute names and their placement, an executable SDK setup block, exception privacy guidance, and linked examples with full commands. No project code or examples changed. The setup block is deliberately startup configuration; prose points to the examples for the complete run/shutdown sequence.
- User's evidence constraint overrides the oneshot instruction to save a temporary diff. Quick review reads the baseline diff directly from git and this untracked plan directly from disk; no patch or log file is written. Task 13 checkbox updates wait until the qualitative portion of V is reviewed.

## Plan Change Log

## Review Triage Log

- 2026-11-30, quick review pass 1: no findings. Verdict counts: high 0, medium 0, low 0, false 0, maybe-false 0. The context-free reviewer read this plan, all seven context files in full, root agent instructions, the baseline README diff, and relevant source/example implementations. No patch, deferral, or unresolved question remains. Thorough lenses were skipped as requested. Requirement 13 introduces no new production/test string owner or library message in this documentation-only change; the README's setup imports only public yapypl API.

## Verification

Run from the repository root, retaining observed results here:

- `uv sync --locked` — environment setup succeeds without updating the lock.
- `uv run --locked ruff format --check` — formatting passes.
- `uv run --locked ruff format` — documented apply-format operation succeeds with no unrelated changes.
- `uv run --locked ruff check` — lint passes.
- `uv run --locked pyright` — no errors or warnings.
- `uv run --locked lint-imports` — all three contracts kept.
- `uv run --locked pytest` — the existing test suite passes.
- `uv run --locked python examples/hello_world.py` — exit 0, three uppercase greetings and readable span lines.
- `uv run --locked python examples/word_count.py` — exit 0, top five counts and readable span lines.
- `uv run --locked python examples/jsonl_to_csv.py` — exit 0, retained five-row CSV path and readable span lines; no application attribute in formatted output.

The first five checks of V plus Requirement 13 qualitative review are mandatory. Markdown code blocks are outside Ruff/Pyright coverage: execute the README setup snippet in memory and verify formatted export using the configured provider; do not add a test file. Review all ten attributes against design §7.2 and their span placement, public API boundaries, exception type/message/stack-trace disclosure, and example learning order. Confirm only the authorized README and task checkboxes change outside this plan, and `uv.lock` retains SHA-256 `edf6c0ee97f43ce8f686d9118a6568c9a7716411024d42dcdab8811a02e930b9`. No dependency-upgrade command is authorized or needed. Cache-only uv options may be used and must be reported.

### Workflow environment

The renderer's initial invocation failed because sandbox DNS could not resolve PyPI for Jinja2; the required escalated retry succeeded and printed the quick-review workflow. Initial `uv run --no-sync` reads failed on the default cache outside the sandbox; escalated retries succeeded. Subsequent read commands use `--no-cache` (and `--locked` after loading the task execution rules). No project dependency or lock change occurred.

### Observed verification — 2026-11-30

Every command below ran from the repository root and exited 0. `--no-cache` avoids the sandbox-restricted default uv cache; it changes no project dependency or command behavior under test.

| Command | Observed result |
| --- | --- |
| `uv sync --locked --no-cache` | Resolved 24 packages; checked 23 packages; setup succeeded. |
| `uv run --locked --no-cache ruff format` | 44 files left unchanged. |
| `uv run --locked --no-cache ruff format --check` | 44 files already formatted. |
| `uv run --locked --no-cache ruff check` | All checks passed. |
| `uv run --locked --no-cache pyright` | 0 errors, 0 warnings, 0 informations. |
| `uv run --locked --no-cache lint-imports` | 3 contracts kept, 0 broken; 41 files, 126 dependencies. |
| `uv run --locked --no-cache pytest` | 434 passed in 1.50s, CPython 3.14.5. |
| `uv run --locked --no-cache python examples/hello_world.py` | Three uppercase greetings in order and 15 readable span lines. |
| `uv run --locked --no-cache python examples/word_count.py` | `clear: 6`, `pipelines: 5`, `messages: 4`, `traces: 3`, `examples: 2`, with 86 readable span lines. |
| `uv run --locked --no-cache python examples/jsonl_to_csv.py` | CSV path and 23 readable span lines; no `example.order.id` in output. |

The CSV remains at `/var/folders/md/1vxtw7w55kg8tz2r5dw2fvt40000gn/T/yapypl-example-n_hnh9nc/orders.csv`, as the example's contract requires. An inline `uv run --locked --no-cache python -` audit read it with `csv.DictReader`, asserted five rows, and checked each Decimal total against quantity times unit price. All assertions passed.

That same inline audit extracted the README's Python block with `re.search(r'```python\n(.*?)\n```', readme, re.S)` and executed it unchanged with `exec(compile(setup, 'README.md tracing setup', 'exec'), namespace)` under redirected stdout. It asserted that the configured provider was the global provider, opened an application span named `readme-setup` with `example.order.id=private-order`, shut the provider down in `finally`, and matched the exported line against `r'\[yapypl\] INFO span=readme-setup duration_ms=\d+\.\d{3}\n'`. The attribute key and value were absent. This passed without creating a test/evidence file.

The audit also asserted the baseline SHA-256 of `uv.lock`, ran `git diff --check` (clean), and inspected status/stat (README plus this plan only before completion bookkeeping). No required automated check was skipped. Regression-before/fix-after evidence is inapplicable: this is documentation for existing behavior, not a bug fix. Markdown, Requirement 13 ownership, and public example imports require qualitative inspection beyond automated coverage.

### Completion

Task 13.3 passed: all V commands, qualitative review, all three example commands, setup and apply-formatting succeeded. Task 13 and 13.1–13.3 are checked after those results. Only the task checkboxes and this plan's final bookkeeping changed after the clean quick review, so no Python check rerun is warranted. The change adds only README documentation and task completion records, with no production changes, new owner, layer, module, dependency, or project location. There are no out-of-task problems, open decisions, skipped required checks, or deferred findings. Automated coverage limitations remain those documented in README; the setup snippet was additionally executed and other Markdown claims inspected. The retained CSV is normal example output, not a build evidence file. This plan holds all build evidence and accompanies the authorized local documentation commit. No push is authorized or performed.

Final inline audit (`uv run --locked --no-cache python -`) exited 0: it compared tasks.md to the baseline using exactly four `- [ ] 13.` to `- [x] 13.` replacements, asserted the tracked diff contained only README.md and tasks.md, asserted this plan was the only untracked file, rechecked the lock digest, and ran `git diff --check` successfully. Git metadata writes for staging and committing require sandbox escalation because `.git` is read-only in this environment; the user already authorized the local commit after review.
