---
title: 'Task 1: Lay out the approved structure, tooling and entry points'
type: chore
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: '9a2127e3cd481e02a430d2744e39e71c1aee17c8'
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

**Problem:** The repository still holds the pre-design skeleton (`src/yapypl/pipeline.py`, `src/yapypl/stage/`), and has no check configuration, no pinned development tools and no documented entry points. The later build tasks have no approved layout to fill and no checks to pass.

**Approach:** Do task 1 of `.kiro/specs/build-a-pipeline-library-with/tasks.md` (subtasks 1.1–1.5) as written, and only task 1: the docstring-only layout of design §3.3, the project map, `pyproject.toml` per design §10.1–§10.5 with a fresh lock, and the entry points and check coverage in `README.md`. Success signal: step 1.5 passes and the task 1 boxes in `tasks.md` are ticked.

## Boundaries & Constraints

**Always:**
- The seven `context:` files are the authority. Where this plan and they differ, they win: stop the affected change and report.
- Create files only at places listed in design §3.3. bmad-build's own files under `_bmad-output/` are exempt from this rule and from the `git status` check of step 1.5.
- `uv lock` runs once, in 1.3, as the one dependency change. Every later command runs with `--locked`.
- The `pyproject.toml` additions are the text of design §10.1–§10.5. `[build-system]` and `.python-version` stay as they are.
- If a tool cannot meet a rule, stop and report. Never weaken a rule, suppress a finding or add an ignore.
- Tick the task 1 boxes only after step 1.5 has passed.
- One local commit at the end. No push.
- The final report says that `uv run --locked pytest` exits with code 5 until task 2 adds tests.

**Never:**
- A remark in `README.md` that a documented command has nothing to run yet. The command table of design §10.6 stays complete, without such a note.
- Code beyond a module docstring in `src/` or `tests/`: no imports, names, re-exports or `__all__`.
- Work of tasks 2–13: `tests/conftest.py`, `tests/stubs.py`, test files, anything under `examples/`, the README sections **Tracing** and **Examples**.
- A file outside design §3.3, such as a `.gitkeep`, a separate tool configuration file or CI.
- Changes to `requirements.md`, `design.md`, the steering files, `AGENTS.md`, `CLAUDE.md`, `.gitignore` or the BMad tooling.
- pytest as a pass criterion: with no tests it exits with code 5 (task 1.5).

</frozen-after-approval>

## Code Map

- `src/yapypl/pipeline.py`, `src/yapypl/stage/` (`__init__.py`, `stage.py`, `feeder_stage.py`, `processor_stage.py`, `splitter_stage.py`, `collector_stage.py`, `message.py`, `handler.py`, `producer.py`, `consumer.py`) -- the skeleton; each file is one docstring line and nothing imports it. Delete.
- `src/yapypl/__init__.py` -- one docstring line of 108 characters, over Ruff's limit of 100. Rewrite the docstring.
- `src/yapypl/py.typed` -- keep untouched.
- `pyproject.toml` -- `[project]` with `dependencies = []`, and `[build-system]` (uv_build). No classifiers, no dev group, no `[tool.*]` table.
- `uv.lock` -- pins only yapypl itself.
- `.venv/` -- exists and holds only the editable yapypl.
- `README.md` -- title, summary, status paragraph, link to the map. Keep these and add below them.
- `docs/PROJECT_MAP.md` -- tree and table describe the skeleton; the `pipeline.py` row claims a root span of a run, which Requirement 5.1 forbids.
- `tests/`, `examples/` -- do not exist on disk.
- `.gitignore` -- already ignores `.venv`, `.pytest_cache/`, `.ruff_cache/` and `.import_linter_cache/`.

## Tasks & Acceptance

**Execution:**
- [x] `src/yapypl/` -- 1.1: delete `pipeline.py` and the `stage/` package. Rewrite `__init__.py` and create the 20 other `.py` files of design §3.3 (`_pipeline.py`, `_errors.py`, 2 in `_core/`, 2 in `_handler/`, 4 in `_tracing/`, 10 in `_stage/`), each holding only a module docstring that states its responsibility from §3.1 and §3.3 -- import-linter needs every layer module to exist.
- [x] `tests/` -- 1.1: create `tests/__init__.py`, `tests/_core/__init__.py`, `tests/_handler/__init__.py`, `tests/_stage/__init__.py` and `tests/_tracing/__init__.py`, docstring only -- the one test scope (PY-4.1).
- [x] `docs/PROJECT_MAP.md` -- 1.2: replace the `src/`, `tests/` and `examples/` branches of the tree with design §3.3. Replace the `pipeline.py` and `stage/` rows with one row each for `src/yapypl/__init__.py`, `_pipeline.py`, `_errors.py`, `_core/`, `_handler/`, `_tracing/`, `_stage/`, `tests/conftest.py`, `tests/stubs.py` and `examples/data/`, and bring the `tests/`, `examples/`, `pyproject.toml` and `README.md` rows up to date -- the map is the only description of the structure.
- [x] `pyproject.toml` -- 1.3: add the classifier, the dependencies, the `dev` group and the `[tool.ruff]`, `[tool.pyright]`, `[tool.importlinter]` and `[tool.pytest.ini_options]` tables from design §10.1–§10.5. Then run `uv lock`, then `uv sync --locked` -- the one deliberate dependency change (11.6).
- [x] `README.md` -- 1.4: add the line "Tested on CPython 3.14; newer versions should work but are not tested", a **Development** section (the complete command table of design §10.6, Node.js note of §10.3) and a **Checks** section (coverage of each check as in §10.2–§10.5; Requirement 13 is checked in review).
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- 1.5: run the verification below, then tick `1` and `1.1`–`1.5`.

**Acceptance Criteria:**
- Given the finished tree, when `uv sync --locked` and the first four commands of V run from the repository root, then each exits with code 0.
- Given the three contracts, when `uv run --locked lint-imports` runs, then it reports 3 kept and 0 broken.
- Given Ruff's `include`, when `uv run --locked ruff check --show-files` runs, then it lists exactly the 26 `.py` files of `src/` and `tests/`.
- Given `src/` and `tests/`, when their `.py` files are searched for `import`, `from`, `def`, `class` or an assignment at the start of a line, then nothing is found.
- Given the checks have passed and the boxes are not yet ticked, when `git status --short --untracked-files=all` runs, then it shows only files of 1.1–1.4, apart from `_bmad-output/`.
- Given the README, when it is searched, then it holds the "Tested on CPython 3.14" line once and every command of design §10.6.

## Implementation Notes

- Implemented by one subagent on 2026-11-30. The orchestrating session then read the whole diff and reran the commands of Verification; the results below are from that rerun.
- `uv lock` resolved 23 packages. The seven declared packages sit at the floors of design §10.1.
- Pyright exits with code 0 and prints `File or directory "/Users/lissdx/dev/ai-engineering/yapypl/examples" does not exist.` The folder arrives with task 12.
- `uv run --locked pytest` exits with code 5 ("collected 0 items") until task 2 adds tests.
- The three import-linter contracts are kept over 26 files and 0 imports. The run shows that the configuration loads and that every layer module exists, and nothing more yet.
- README: the example row of the §10.6 table names the other two scripts where the design says "(and the other two)".

## Plan Change Log

## Review Triage Log

**Pass 1, 2026-11-30, quick lens.** Verdicts: high 0, medium 1, low 1, false 0, maybe-false 0. No patch, no loopback.

| # | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- |
| 1 | `README.md`, **Checks**, import-linter bullet (text of design §10.4): "Pyright covers its private use" for `examples/` claims more than Pyright checks. | medium | defer | Probe with the pinned Pyright 1.1.414, strict mode, `reportPrivateUsage = "error"`: `from probelib._inner import Thing`, `from probelib._inner._impl import Thing` and `from yapypl._stage import _producer` pass; only `from probelib._inner._impl import _hidden` is reported. `examples/` is outside import-linter's `root_packages`. From task 12 on, an example that imports a public name from a private module passes V against Requirements 8.7 and 12.2. The wording is the approved design's, so the correction is Yuri's decision. |
| 2 | `pyproject.toml`, `[tool.pyright]`, `{ root = "tests", ... }` (text of design §10.3): Pyright does not resolve `from tests.<module> import ...` inside the test package. | low | defer | Same probe: `from tests.stubs import VALUE` gives `Import "tests.stubs" could not be resolved (reportMissingImports)`; `from ..stubs import VALUE` and `from stubs import VALUE` resolve. No file imports anything yet, so no task 1 criterion is affected. From task 3 on, test files must use relative imports, or the table changes: Yuri's decision. |

## Design Notes

- **`examples/` is missing until task 12.** Git tracks no empty folder, so Pyright's `include` names a path that does not exist. Expected: Pyright prints that the path does not exist and still exits with code 0. Do not create the folder or a placeholder. Report the message verbatim. If Pyright exits non-zero because of it, stop: that is Yuri's decision.
- **One owner of the commands.** The map's `tests/` row points to the README's test command and does not repeat it.
- **Docstring shape:** one line of at most 100 characters where it fits, for example in `_stage/_producer.py`:

  ```python
  """The producer: the sending end of the stream between two neighbouring stages."""
  ```

- **import-linter:** run `lint-imports` from the repository root; the `tests` package is importable only from there. The contract type `private_modules` exists in import-linter 2.17 and takes `ignore_imports` and `unmatched_ignore_imports_alerting` (documentation read on 2026-11-30).
- **`uv lock` needs PyPI.** If it fails, or resolves a version below a floor of design §10.1, stop and report.
- **Outside the task, report only:** `docs/PROJECT_MAP.md` does not list the BMad tooling (`_bmad/`, `_bmad-output/`, `.agents/`, `.claude/`, `skills-lock.json`).

## Verification

**Commands** (from the repository root, without `cd`):
- `uv lock` -- expected: exit 0; `uv.lock` pins `anyio`, `opentelemetry-api`, `opentelemetry-sdk`, `import-linter`, `pyright`, `pytest`, `ruff` and what they need. Once, in 1.3.
- `uv sync --locked` -- expected: exit 0.
- `uv run --locked ruff format --check` -- expected: exit 0, 26 files already formatted.
- `uv run --locked ruff check` -- expected: exit 0.
- `uv run --locked ruff check --show-files` -- expected: the 26 `.py` files of `src/` and `tests/`, nothing else.
- `uv run --locked pyright` -- expected: exit 0, 0 errors.
- `uv run --locked lint-imports` -- expected: exit 0, 3 contracts kept, 0 broken.
- `git -C /Users/lissdx/dev/ai-engineering/yapypl status --short --untracked-files=all` -- expected: only files of 1.1–1.4 and `_bmad-output/`.

Observation only, never a pass criterion: `uv run --locked pytest` -- expected: exit code 5, no tests collected. The final report states the observed code and that it stays 5 until task 2 adds tests.

**Manual checks:**
- Requirement 13 (the review step of V): the changed Python files hold docstrings only, so no string that carries meaning is written yet.
- `README.md` against design §10.2–§10.6 and `docs/PROJECT_MAP.md` against design §3.3, line by line.
