# Project map

Where everything in this project lives and what each place is for. This map is the only description of the project structure; other documents link here. Update it in the same change that adds, moves or removes a place. A place is listed only when it exists or is decided.

```text
yapypl/
├── README.md
├── AGENTS.md
├── CLAUDE.md
├── pyproject.toml
├── uv.lock
├── .python-version
├── .gitignore
├── .github/
│   └── workflows/
│       └── checks.yml
├── .kiro/
│   ├── steering/
│   │   ├── architecture.md
│   │   ├── python.md
│   │   └── implementation-rules.md
│   └── specs/
│       └── <feature>/
│           ├── requirements.md
│           ├── design.md
│           └── tasks.md
├── docs/
│   └── PROJECT_MAP.md
├── prompts/
├── src/
│   └── yapypl/
│       ├── __init__.py
│       ├── py.typed
│       ├── _pipeline.py
│       ├── _errors.py
│       ├── _core/
│       │   ├── __init__.py
│       │   └── _formats.py
│       ├── _handler/
│       │   ├── __init__.py
│       │   └── _handler.py
│       ├── _tracing/
│       │   ├── __init__.py
│       │   ├── _names.py
│       │   ├── _spans.py
│       │   └── _format.py
│       └── _stage/
│           ├── __init__.py
│           ├── _envelope.py
│           ├── _producer.py
│           ├── _consumer.py
│           ├── _control.py
│           ├── _stage.py
│           ├── _feeder.py
│           ├── _processor.py
│           ├── _splitter.py
│           └── _collector.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── stubs.py
│   ├── test_api.py
│   ├── test_pipeline.py
│   ├── test_tracing_config.py
│   ├── _core/
│   │   ├── __init__.py
│   │   └── test_formats.py
│   ├── _handler/
│   │   ├── __init__.py
│   │   └── test_handler.py
│   ├── _stage/
│   │   ├── __init__.py
│   │   ├── harness.py
│   │   ├── test_producer_consumer.py
│   │   ├── test_feeder.py
│   │   ├── test_processor.py
│   │   ├── test_splitter.py
│   │   └── test_collector.py
│   └── _tracing/
│       ├── __init__.py
│       ├── test_spans.py
│       └── test_format.py
└── examples/
    ├── hello_world.py
    ├── word_count.py
    ├── jsonl_to_csv.py
    └── data/
        ├── words.txt
        └── orders.jsonl
```

| Path | Holds | Purpose |
| --- | --- | --- |
| `README.md` | What yapypl is, its status and tested Python version, the development commands and what each check covers | Entry point for a person or an agent; the one place that documents the commands |
| `AGENTS.md` | Where an agent finds the rules, the spec and the map, and how it works here | Read by any coding agent at the start of its work in this repository |
| `CLAUDE.md` | Imports of `AGENTS.md` and the three steering files | Loaded by Claude Code in a session started here |
| `pyproject.toml` | The Python package, its runtime and development dependencies, and the configuration of Ruff, Pyright, import-linter and pytest | Install and run everything with `uv`; the import-linter contracts declare the modules and their layers |
| `uv.lock` | The exact versions of the dependencies | Written by `uv`; keeps every install the same |
| `.python-version` | The Python version of the project | Read by `uv` to pick the interpreter |
| `.gitignore` | What git does not track: Python build output and the local environment | Keeps `.venv` and caches out of git |
| `.github/workflows/checks.yml` | The GitHub Actions workflow that sets up the environment and runs the five checks of `README.md` | Runs on every pull request and every push to `main` |
| `.kiro/steering/` | The project's rules: `architecture.md` (module boundaries, ownership, checks), `python.md` (their Python binding), `implementation-rules.md` (how an agent works on a task and reports) | Read by every agent before it writes a spec, a design or code |
| `.kiro/specs/` | The specs, written with Kiro Spec Builder, one folder per feature: `requirements.md`, `design.md`, `tasks.md` | The rules the code follows; read a feature's spec before building or changing it |
| `docs/PROJECT_MAP.md` | This map | Where everything lives |
| `prompts/` | The prompts of the build tasks, one file per task, numbered in build order | Given to the implementer, one task at a time |
| `src/yapypl/` | The library package | What an application imports |
| `src/yapypl/__init__.py` | The nine public names of the library, re-exported from the private files and modules | The public API: the only names an application uses |
| `src/yapypl/py.typed` | The marker that the package ships type hints | Read by type checkers |
| `src/yapypl/_pipeline.py` | The `Pipeline`: the builder rules and `run()`, which connects the stages and runs them; the build-error templates | The entry point of the library |
| `src/yapypl/_errors.py` | `PipelineBuildError` and `PipelineRunError` | The two errors a build or a run raises |
| `src/yapypl/_core/` | The shared lower level: the library name and the message formats, the common one and the four specific ones (`_formats.py`) | Every message of the library is built through these formats |
| `src/yapypl/_handler/` | The contracts an application implements: `Message`, the four handler base classes, the handler roles and methods (`_handler.py`) | What an application subclasses to write its messages and handlers |
| `src/yapypl/_tracing/` | Everything OpenTelemetry: span names, attribute keys, tracer name and version (`_names.py`), the outer span, the W3C carrier and the call span (`_spans.py`), `format_span` and its line fields (`_format.py`) | Traces every handler call and formats a finished span as one readable line |
| `src/yapypl/_stage/` | Running one stage: the `Stage` base (`_stage.py`), the feeder, processor, splitter and collector stages, the producer and consumer ends of the streams, the envelope, run control and stage failures | The `Stage` base is the one place that calls a handler |
| `tests/` | Tests of the library, the only test-code scope; their folders mirror `src/yapypl/` | Run them with the test command of `README.md` |
| `tests/conftest.py` | The shared fixtures: the AnyIO backend and the in-memory span exporter | Lets the tests run pipelines and check the spans they emit |
| `tests/stubs.py` | Stub messages and stub handlers for every role | The only messages and handlers the tests use |
| `tests/_stage/harness.py` | The test code the stage tests share: building a stage with its streams, run control and tracer, feeding and receiving, waiting, reading spans | Used by the tests of the four stages and of the pipeline |
| `examples/` | Three runnable examples in learning order (`hello_world.py`, `word_count.py`, `jsonl_to_csv.py`), each a composition root that sets up tracing and runs a small pipeline | Show how an application uses yapypl |
| `examples/data/` | The input files of the examples: `words.txt` and `orders.jsonl` | Read by `word_count.py` and `jsonl_to_csv.py` |
