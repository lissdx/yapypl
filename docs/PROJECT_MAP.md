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
│       ├── pipeline.py
│       └── stage/
│           ├── stage.py
│           ├── feeder_stage.py
│           ├── processor_stage.py
│           ├── splitter_stage.py
│           ├── collector_stage.py
│           ├── message.py
│           ├── handler.py
│           ├── producer.py
│           └── consumer.py
├── tests/
└── examples/
```

| Path | Holds | Purpose |
| --- | --- | --- |
| `README.md` | What yapypl is and its status | Entry point for a person or an agent |
| `AGENTS.md` | Where an agent finds the rules, the spec and the map, and how it works here | Read by any coding agent at the start of its work in this repository |
| `CLAUDE.md` | Imports of `AGENTS.md` and the three steering files | Loaded by Claude Code in a session started here |
| `pyproject.toml` | The Python package and its dependencies | Install and run everything with `uv` |
| `uv.lock` | The exact versions of the dependencies | Written by `uv`; keeps every install the same |
| `.python-version` | The Python version of the project | Read by `uv` to pick the interpreter |
| `.gitignore` | What git does not track: Python build output and the local environment | Keeps `.venv` and caches out of git |
| `.kiro/steering/` | The project's rules: `architecture.md` (module boundaries, ownership, checks), `python.md` (their Python binding), `implementation-rules.md` (how an agent works on a task and reports) | Read by every agent before it writes a spec, a design or code |
| `.kiro/specs/` | The specs, written with Kiro Spec Builder, one folder per feature: `requirements.md`, `design.md`, `tasks.md` | The rules the code follows; read a feature's spec before building or changing it |
| `docs/PROJECT_MAP.md` | This map | Where everything lives |
| `prompts/` | The prompts of the build tasks, one file per task, numbered in build order | Given to the implementer, one task at a time |
| `src/yapypl/` | The library package | What an application imports |
| `src/yapypl/py.typed` | The marker that the package ships type hints | Read by type checkers |
| `src/yapypl/pipeline.py` | The `Pipeline`: the builder that connects the stages and runs them; it opens the root span of a run | The entry point of the library |
| `src/yapypl/stage/` | The `Stage` base, the feeder, processor, splitter and collector stages, the message, the handler kinds, producers and consumers | The `Stage` base is the one place that calls a handler |
| `tests/` | Tests of the library; their folders mirror `src/yapypl/` | Run them with `uv run pytest` |
| `examples/` | Runnable examples, each a composition root that sets up tracing and runs a small pipeline | Show how an application uses yapypl |
