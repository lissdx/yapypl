---
title: 'Task 12: runnable examples'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: '54a2178171bf6cedbe920e17efa8380f664dc9db'
route: full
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

**Problem:** New users need task 12's three runnable examples of processing, word counting, and file conversion with tracing.

**Approach:** Implement only task 12 and design §12, then run its examples, standard verification V, and quick review.

**Success signal:** All three example commands exit 0 with correct results and readable span lines; step 12.4 passes; only task 12's boxes are ticked.

## Boundaries & Constraints

**Always:** Implementers and reviewers read all seven `context:` files directly and fully. Each standalone script uses local typed messages, synchronous handlers, and only `from yapypl import ...`. Follow design §12's global SDK setup and `anyio.run(pipeline.run)` without passing a provider to Pipeline. Inputs are script-relative; retain the temporary CSV. Use uv and the pinned lock. Keep all evidence here. A local commit after review is authorized.

**Never:** Implement task 13, change library behavior/API, import tests/private modules into examples, add dependencies, extra project files, shared infrastructure, or evidence files, or push. BMad `_bmad-output/` files are exempt from design §3.3.

## I/O & Edge-Case Matrix

| Scenario | Input | Expected behavior | Error handling |
| --- | --- | --- | --- |
| Greetings | Three greetings in a list | Return and print three uppercase strings, preserving order | Successful run |
| Word normalization | Original paragraph with repeated words, punctuation, mixed case, and a punctuation-only token | Strip boundary punctuation, lowercase, omit empty words, print five most frequent words/counts | Empty normalized words are ignored |
| Orders | Five JSONL orders: id, item, quantity, unit_price | Decimal parsing; five ordered CSV rows with exact totals; print retained temporary path | Successful run |
| Trace privacy | TotalProcessor sets example.order.id on its current span | Export readable lines with no example.order.id field | No error expected |

</frozen-after-approval>

## Code Map

- `src/yapypl/__init__.py`: all public exports exist.
- `src/yapypl/_handler/_handler.py`: generic contracts; custom constructors call `super().__init__(name=..., description=...)`. Never import this private path into examples.
- `src/yapypl/_pipeline.py`: chained builders, typed collector result, provider resolved at run time; unchanged.
- `src/yapypl/_tracing/_format.py`: reuse public `format_span`; it excludes application attributes.
- `pyproject.toml`: Ruff and strict Pyright already cover examples with private usage errors; unchanged.
- `README.md`, `docs/PROJECT_MAP.md`: commands and all five example paths already documented; unchanged.
- `examples/`: absent. Existing pytest covers library behavior, not examples.

## Tasks & Acceptance

**Execution:**

- [x] `examples/hello_world.py` — add GreetingFeeder, UpperProcessor, GreetingCollector, a local Message type, and the runnable composition root.
- [x] `examples/data/words.txt`, `examples/word_count.py` — add original input and LineFeeder → WordSplitter → WordNormalizer → WordCounter; use `str.strip(string.punctuation)` and `collections.Counter`, skipping empty words.
- [x] `examples/data/orders.jsonl`, `examples/jsonl_to_csv.py` — add five orders and OrderFeeder → TotalProcessor → CsvCollector. Use `json.loads(line, parse_float=Decimal)`; annotate via `trace.get_current_span()`. Write CSV in `finish()` using `tempfile.mkdtemp(prefix="yapypl-example-")`; return its Path.
- [x] These five files — smoke-check the matrix, including empty normalized words and CSV totals, without new files.
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` — tick 12.1–12.4 and task 12 only after their checks pass; record outcomes and quick-review findings here, then make the authorized local commit.

**Acceptance Criteria:**

- Given bundled inputs and the locked environment, when each example runs from the repository root, then it exits 0 and produces the matrix's result plus one `format_span` line per finished span.
- Given the completed change, when V and qualitative review run, then all checks pass, example imports use only the supported public boundary, and only task 12 is marked complete.

## Implementation Notes

- 2026-11-30: Yuri approved the plan and continued. The coordinator performs quick review and the final commit; the implementation agent returns without committing. Evidence stays in this plan, including any inline smoke assertions used for the matrix audit; no patch/log files are created. The task 12.4 boxes wait for the coordinator's completed review.
- Coordinator inspected the full staged diff against baseline directly, including new files. In accordance with Yuri's evidence constraint, no temporary diff/patch file was written. Staging required sandbox escalation to write `.git/index`; no remote operation was performed.

## Plan Change Log

## Review Triage Log

- 2026-11-30, pass 1, quick lens: no findings. Verdict counts: high 0, medium 0, low 0, false 0, maybe-false 0. Reviewer read all seven context files, repository instructions, the full baseline diff, and surrounding handler/pipeline/formatter contracts. No patch, loopback, or deferral required. Coordinator also confirmed public-only example imports and Requirement 13 compliance within its stated scope. Matrix audit and all V checks passed before review; step 12.4 is satisfied.

## Design Notes

Repeat local messages, handlers, and tracing setup so each script is copyable. Each owns its domain and input; no new module/layer. Main guards prevent work on import. Low risk: examples and bookkeeping only. More than 100 implementation lines selects the full route.

## Verification

Run from the repository root:

- `uv run --locked python examples/hello_world.py` — exit 0, correct uppercase list and span lines.
- `uv run --locked python examples/word_count.py` — exit 0, independently checked top five counts and span lines; punctuation-only input contributes no count.
- `uv run --locked python examples/jsonl_to_csv.py` — exit 0, readable retained CSV path and span lines; inspect five rows and Decimal totals; no application attribute in output.
- `uv run --locked ruff format --check` — all covered Python files formatted.
- `uv run --locked ruff check` — no lint findings.
- `uv run --locked pyright` — no type/private-usage findings, including examples.
- `uv run --locked lint-imports` — all three contracts kept.
- `uv run --locked pytest` — existing suite passes.

Review public-only imports directly: automated boundary checks cannot prove this. Review Requirement 13 within its scope/exceptions, SDK wiring, resources, and Decimal arithmetic. Confirm `uv.lock` unchanged. Record actual commands/results here, including sandbox cache options. Task 12 and design §11 use example smoke runs rather than new pytest files.

### Implementation verification — 2026-11-30

The implementer loaded all seven context files fully before editing. Added exactly the five planned example/input files. Each script owns its local typed messages, synchronous handlers, and composition root; no independent module, shared infrastructure, or new dependency was introduced. Both inputs are script-relative. The CSV is retained after the run.

All commands below ran from the repository root with the pinned lock. The initial plan-read command, `uv run --no-sync python -c ...`, failed because the sandbox could not open uv's default cache; its escalated retry succeeded. Subsequent commands use `--no-cache` to avoid that cache access without changing the locked dependency set.

| Command | Observed result |
| --- | --- |
| `uv run --no-cache --locked python examples/hello_world.py` | Exit 0; ordered uppercase list `['HELLO, WORLD!', 'WELCOME TO YAPYPL!', 'HAPPY PIPELINING!']`; 15 readable span lines. |
| `uv run --no-cache --locked python examples/word_count.py` | Exit 0; `clear: 6`, `pipelines: 5`, `messages: 4`, `traces: 3`, `examples: 2`; 86 readable span lines. |
| `uv run --no-cache --locked python examples/jsonl_to_csv.py` | Exit 0; retained CSV with five ordered rows and exact totals `12.75`, `0.70`, `39.90`, `10.00`, `6.00`; 23 readable span lines, none with `example.order.id`. |
| `uv run --no-cache --locked ruff format --check` | Final exit 0; 44 files already formatted. |
| `uv run --no-cache --locked ruff check` | Final exit 0; all checks passed. |
| `uv run --no-cache --locked pyright` | Exit 0; 0 errors, 0 warnings, 0 informations. |
| `uv run --no-cache --locked lint-imports` | Exit 0; 3 contracts kept, 0 broken; 41 files and 126 dependencies analyzed. |
| `uv run --no-cache --locked pytest` | Exit 0; 434 tests passed in 1.54s on Python 3.14.5. |
| `uv run --no-cache --locked git diff -- uv.lock pyproject.toml README.md docs/PROJECT_MAP.md src tests` | Exit 0, no output: lock, configuration, documentation, library, and tests unchanged. |

The initial Ruff format/lint pass found one 102-character line in `hello_world.py`. `uv run --no-cache --locked ruff format` reformatted that file only; the final complete V run above passed.

Implementation inspection found only `from yapypl import ...` public imports in the examples. Each script uses the global SDK provider, `SimpleSpanProcessor(ConsoleSpanExporter(formatter=format_span))`, and `anyio.run(pipeline.run)` without passing a provider to `Pipeline`. Custom handler constructors call `super().__init__`; file handles use context managers; the application shuts down its provider in `finally`. Decimal values come directly from JSON's `parse_float=Decimal` and stay Decimal through multiplication and CSV writing. Requirement 13.1 covers the production package and tests; 13.8 permits the examples' input strings and their own printed output. The order attribute has one local named owner.

The inline matrix audit below exited 0, independently counted words with a regex, checked punctuation-only normalization, exact ordered CSV contents, readable span counts/form, trace privacy, and silent imports with no global provider change. It creates no project/evidence file. Its retained output is `/var/folders/md/1vxtw7w55kg8tz2r5dw2fvt40000gn/T/yapypl-example-4hiuxlsz/orders.csv`. The initial direct CSV run also retained `/var/folders/md/1vxtw7w55kg8tz2r5dw2fvt40000gn/T/yapypl-example-ugi8kkb3/orders.csv`.

```sh
uv run --no-cache --locked python - <<'PY'
import ast
import contextlib
import csv
import io
import json
import re
import runpy
import subprocess
from collections import Counter
from decimal import Decimal
from pathlib import Path

from opentelemetry import trace

root = Path.cwd()
text = (root / "examples/data/words.txt").read_text(encoding="utf-8")
expected_counts = Counter(re.findall(r"[A-Za-z]+", text.lower()))
expected_top = [("clear", 6), ("pipelines", 5), ("messages", 4), ("traces", 3), ("examples", 2)]
assert expected_counts.most_common(5) == expected_top

before = trace.get_tracer_provider()
import_output = io.StringIO()
with contextlib.redirect_stdout(import_output):
    for name in ("hello_world", "word_count", "jsonl_to_csv"):
        namespace = runpy.run_path(str(root / "examples" / f"{name}.py"))
        if name == "word_count":
            word_example = namespace
assert import_output.getvalue() == ""
assert trace.get_tracer_provider() is before
normalize = word_example["WordNormalizer"](name="audit-normalize", description="Audit normalization")
counter = word_example["WordCounter"]()
for token in ("...", "!!!", "(MiXeD)", "mixed,"):
    counter.handle(normalize.handle(word_example["Word"](token)))
assert counter.finish() == Counter({"mixed": 2})

trace_pattern = re.compile(
    r"\[yapypl\] INFO (?:role=\w+ handler=[\w-]+ stage=\d+(?: message=\d+)?"
    r"|pipeline=[\w-]+ message=\d+) duration_ms=\d+\.\d{3}"
)
expected_spans = {
    "hello_world": 15,
    "word_count": 2 * (len(text.splitlines()) + 1) + len(text.splitlines()) + 2 * len(text.split()) + 1,
    "jsonl_to_csv": 23,
}
outputs = {}
for name, span_count in expected_spans.items():
    completed = subprocess.run(
        ["uv", "run", "--no-cache", "--locked", "python", f"examples/{name}.py"],
        cwd=root, capture_output=True, text=True, check=True, timeout=30,
    )
    assert completed.stderr == "", completed.stderr
    lines = completed.stdout.splitlines()
    span_lines = [line for line in lines if line.startswith("[yapypl]")]
    assert len(span_lines) == span_count, (name, len(span_lines), span_count)
    assert all(trace_pattern.fullmatch(line) for line in span_lines)
    assert "example.order.id" not in completed.stdout
    outputs[name] = [line for line in lines if not line.startswith("[yapypl]")]
    print(f"{name}: exit 0; {span_count} readable span lines")

assert ast.literal_eval(outputs["hello_world"][0]) == [
    "HELLO, WORLD!", "WELCOME TO YAPYPL!", "HAPPY PIPELINING!"
]
assert outputs["word_count"] == [f"{word}: {count}" for word, count in expected_top]
orders = [
    json.loads(line, parse_float=Decimal)
    for line in (root / "examples/data/orders.jsonl").read_text(encoding="utf-8").splitlines()
]
assert len(orders) == 5
assert all(isinstance(order["unit_price"], Decimal) for order in orders)
csv_path = Path(outputs["jsonl_to_csv"][0])
assert csv_path.is_file()
assert csv_path.name == "orders.csv"
assert csv_path.parent.name.startswith("yapypl-example-")
with csv_path.open(encoding="utf-8", newline="") as source:
    reader = csv.DictReader(source)
    assert reader.fieldnames == ["id", "item", "quantity", "unit_price", "total"]
    rows = list(reader)
assert rows == [
    {key: str(value) for key, value in order.items()}
    | {"total": str(order["quantity"] * order["unit_price"])}
    for order in orders
]
assert [row["total"] for row in rows] == ["12.75", "0.70", "39.90", "10.00", "6.00"]
print("Smoke matrix passed: ordered greetings, independent word counts, empty-word omission, exact ordered CSV totals, trace privacy, and silent imports.")
print(f"Retained CSV: {csv_path}")
PY
```

Observed audit output:

```text
hello_world: exit 0; 15 readable span lines
word_count: exit 0; 86 readable span lines
jsonl_to_csv: exit 0; 23 readable span lines
Smoke matrix passed: ordered greetings, independent word counts, empty-word omission, exact ordered CSV totals, trace privacy, and silent imports.
Retained CSV: /var/folders/md/1vxtw7w55kg8tz2r5dw2fvt40000gn/T/yapypl-example-4hiuxlsz/orders.csv
```

Task 12.1–12.3 are checked after their smoke checks passed. Task 12, task 12.4, the final execution checkbox, quick-review findings, and the authorized commit remain with the coordinator as specified in Implementation Notes. Task 13 is unchanged. Every started check finished; no server or watcher was started. No out-of-scope issue or unresolved implementation decision was found.

Final scope audit: `uv run --no-cache --locked git diff --check` exited 0; `uv run --no-cache --locked git status --short` showed only the task list, this plan, and `examples/`; `uv run --no-cache --locked git diff -- .kiro/specs/build-a-pipeline-library-with/tasks.md` showed only 12.1–12.3 changing to checked; `uv run --no-cache --locked rg --files examples` listed exactly the five planned files.

### Coordinator verification — 2026-11-30

Independently reran `uv run --locked --no-cache ruff format --check` (44 files formatted), `ruff check` (clean), `pyright` (0 errors/warnings/informations), `lint-imports` (3 contracts kept), and `pytest` (434 passed in 1.53s), each with the same uv prefix. All exited 0. Executed the exact inline smoke audit above from this plan in memory using `uv run --locked --no-cache python -`; every matrix assertion passed again, including all three example commands and 15/86/23 formatted lines. The retained CSV was `/var/folders/md/1vxtw7w55kg8tz2r5dw2fvt40000gn/T/yapypl-example-m5b37xjb/orders.csv`.

An additional inline `uv run --locked --no-cache python -` check loaded `jsonl_to_csv.py` with `runpy.run_path`, created its TotalProcessor and an order (7 × Decimal("0.10")), and called the processor within an SDK current span using a local provider and InMemorySpanExporter. Assertions passed: the finished span contained `example.order.id == "audit-order"`, the result total was Decimal("0.70"), and public `format_span(span)` contained neither the attribute key nor its value. Provider shutdown completed. This confirms annotation happens, rather than merely observing its absence from console output. No file was created by this additional check.

### Completion

Task 12 and 12.1–12.4 are complete following successful standard verification, smoke assertions, and the quick review with no findings. Only bookkeeping changed after review; no code recheck was needed. Task 13 remains unchecked. No new independent module or layer was added: hello_world owns the greeting example for its composition root; word_count owns normalization/counting and words.txt for its composition root; jsonl_to_csv owns order conversion and orders.jsonl for its composition root. No open decision, unrelated problem, skipped required check, or deferred finding remains. Example import boundaries and Requirement 13 are inspection results, outside the automated check coverage stated in the design. CSV outputs intentionally remain in temporary directories. This built plan accompanies the authorized local commit; no push is authorized or performed.
