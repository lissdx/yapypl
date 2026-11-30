# yapypl

Yet another Python pipeline: a small in-process pipeline library. A feeder, processors, splitters and a collector run concurrently and pass messages through streams; every handler call is traced with OpenTelemetry.

Status: the spec is approved, and the library is being built task by task from [`.kiro/specs/build-a-pipeline-library-with/tasks.md`](.kiro/specs/build-a-pipeline-library-with/tasks.md). Until a module's task is done, the module holds only its purpose.

Where everything lives: [`docs/PROJECT_MAP.md`](docs/PROJECT_MAP.md).

Tested on CPython 3.14; newer versions should work but are not tested.

## Development

One set of commands sets up the environment, runs the tests and runs every check. People, agents and automation all use these commands. Run them from the repository root.

| Operation | Command |
| --- | --- |
| Set up the environment | `uv sync --locked` |
| Run the tests | `uv run --locked pytest` |
| Check formatting | `uv run --locked ruff format --check` |
| Apply formatting | `uv run --locked ruff format` |
| Lint | `uv run --locked ruff check` |
| Type check | `uv run --locked pyright` |
| Check module boundaries | `uv run --locked lint-imports` |
| Run an example | `uv run --locked python examples/hello_world.py`; likewise `examples/word_count.py` and `examples/jsonl_to_csv.py` |

Every command runs on the versions pinned in `uv.lock`. With `--locked`, a command fails instead of changing a lock that no longer matches `pyproject.toml`. uv takes the Python version from `.python-version`.

None of these commands updates a dependency. Updating dependencies (`uv lock --upgrade`) is a separate, deliberate change and is not part of this set.

Platform note: Pyright runs on Node.js. The `nodejs` extra of the `pyright` development dependency installs Node from the `nodejs-wheel-binaries` package, so no separate Node install is needed.

## Checks

Each check is configured in `pyproject.toml` and proves the absence of violations only inside its coverage.

- **Ruff** (formatting and lint) analyses the Python files of `src/`, `tests/` and `examples/`, listed in its `include` setting. It checks nothing else in the repository: not the installed BMad tooling (`_bmad/`, `.agents/`, `.claude/`), which is third-party code the build never edits, and not the Python code blocks in Markdown files. It finds style and lint findings of the selected rules. It cannot see types, imports between modules, or behaviour.
- **Pyright** (types) analyses `src/`, `tests/` and `examples/`. It finds type errors, and the use of private names in production code and in `examples/`; inside `tests/` private use is allowed. It cannot see dynamic imports, or a public name imported from a private module, such as `from yapypl._stage import Producer`.
- **import-linter** (module boundaries) analyses the packages `yapypl` and `tests`: their static imports, including those under `TYPE_CHECKING`. It finds an import from a lower layer of the modules to a higher one, an import between the independent modules `_tracing` and `_handler`, an import of another package's private module, and an import of `tests` from production code; tests may reach any module's internals. It cannot see `examples/` (not a package; that the examples use only the public API is checked in review), dynamic imports, or dependencies through a published format, such as the span attribute keys or the W3C carrier.
- **pytest** (behaviour) runs the tests in `tests/`. They cover the behaviour of Requirements 1–7 and 14 of [`requirements.md`](.kiro/specs/build-a-pipeline-library-with/requirements.md), and a warning counts as a failure. The tests do not run the examples.

Requirement 13 (no magic strings; standard message formats) has no automated check; the review of every change checks it.
