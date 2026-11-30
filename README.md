# yapypl

Yet another Python pipeline: a small in-process pipeline library. A feeder, processors, splitters and a collector run concurrently and pass messages through streams; every handler call is traced with OpenTelemetry.

Status: version 0.1.0, built from the approved spec in [`.kiro/specs/build-a-pipeline-library-with/`](.kiro/specs/build-a-pipeline-library-with/); every task of [`tasks.md`](.kiro/specs/build-a-pipeline-library-with/tasks.md) is done.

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

GitHub Actions runs `uv sync --locked` and the five check commands above on every pull request and every push to `main` ([`.github/workflows/checks.yml`](.github/workflows/checks.yml)).

A version of the library is a git tag `vX.Y.Z` on `main`. Another project lists `yapypl` in its `dependencies` and takes a version through uv's git source:

```toml
[tool.uv.sources]
yapypl = { git = "https://github.com/lissdx/yapypl", tag = "v0.1.0" }
```

## Tracing

Each message produced by the feeder gets its own trace, even when an application span is current when `run()` starts. No span covers the whole pipeline run.

- The feeder opens an **outer span**, named `message <pipeline name>`, as the trace root. It attaches that span's W3C Trace Context alongside the message and ends the span before sending the message. The outer span is short: its duration does not measure the message's full processing time.
- Each handler call has a **call span**, named `<handler role> <handler name>`. The feeder step and all later calls on that message are sibling children of its outer span, including calls on a splitter's parts. Their parent comes from the context carried with the message, even after the outer span has ended. A call span measures the handler call, excluding time waiting to receive or send a message.
- The final feeder step that finds the iterator exhausted produces an additional outer span and feeder call span, both marked `yapypl.feeder.exhausted=true`; it produces no message. The collector's `finish()` call handles no message and is the root of a separate trace, with no `yapypl.message.index`.

Call spans are current in the handler's worker thread. A handler can add attributes or events through the OpenTelemetry API, and spans started inside it become children of its call span. The library carries context separately from application messages and neither uses nor changes the application's global propagator.

The library sets these attributes:

| Attribute | Meaning and where it appears |
| --- | --- |
| `yapypl.pipeline.name` | Pipeline name; every outer and call span. |
| `yapypl.message.index` | Zero-based feeder step/message index; outer spans and all call spans except `finish()`, including the exhausting step. Split parts retain their input's index. |
| `yapypl.handler.role` | `feeder`, `processor`, `splitter` or `collector`; call spans. |
| `yapypl.handler.name` | Application-supplied handler name; call spans. |
| `yapypl.handler.description` | Application-supplied handler description; call spans. |
| `yapypl.handler.method` | `produce`, `handle` or `finish`; call spans. Each feeder iterator step uses `produce`. |
| `yapypl.stage.index` | Zero-based position of the stage in the pipeline; call spans. |
| `yapypl.call.index` | Zero-based count of calls of that method in that stage during the run; call spans. |
| `yapypl.splitter.parts` | Number of returned parts, including zero; successful splitter call spans. |
| `yapypl.feeder.exhausted` | `true` on the exhausting feeder step's call span and outer span. |

The application owns tracing configuration. Without an OpenTelemetry SDK provider configured, the pipeline runs normally with no-op spans. A pipeline uses the global tracer provider when `run()` starts, unless the application supplies `Pipeline(..., tracer_provider=provider)`. yapypl configures no provider or exporter and sends no data by itself.

To print one readable line per finished span, pass the public `format_span` function to `ConsoleSpanExporter`. The repository's development setup includes the SDK; applications using this exporter need to install the SDK themselves. Configure it once at application startup, before running pipelines:

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from yapypl import format_span

provider = TracerProvider()
provider.add_span_processor(
    SimpleSpanProcessor(ConsoleSpanExporter(formatter=format_span))
)
trace.set_tracer_provider(provider)
```

Run your pipelines after this setup and call `provider.shutdown()` when the application has finished using it. The examples below show the complete setup, run and shutdown sequence.

Call span lines show the role, handler, stage, message index (except for `finish()`) and duration in milliseconds. Outer span lines show the pipeline, message index and duration. Other spans show their name and duration. Durations have three decimal places; `status=ERROR` appears only for failed spans. Application attributes such as `example.order.id` are omitted from these lines but remain on the spans.

yapypl does not record message contents, message representations, handler return values or the collector's result. **Exception messages written by handlers reach the trace:** a failed call records the exception type, message and stack trace as an exception event and ends with status `ERROR`. Keep this in mind when putting application data into exception messages; the console formatter does not print exception events, but other exporters can receive them.

## Examples

After the [development setup](#development), run these from the repository root in learning order. Each prints its result and readable span lines; inputs are bundled, so no external service or credentials are needed.

1. [Hello world](examples/hello_world.py) introduces a feeder, an uppercase processor and a list collector using three greetings, with tracing configured by the application.

   ```sh
   uv run --locked python examples/hello_world.py
   ```

2. [Word count](examples/word_count.py) adds text-file input, a splitter and word normalization, then prints the five most frequent words and their counts.

   ```sh
   uv run --locked python examples/word_count.py
   ```

3. [JSON Lines to CSV](examples/jsonl_to_csv.py) adds structured input, Decimal order totals, CSV output in `finish()` and the custom call-span attribute `example.order.id`; it prints the path to a five-row CSV in a new temporary directory left in place for inspection.

   ```sh
   uv run --locked python examples/jsonl_to_csv.py
   ```
