---
title: 'Task 2: Message formats in _core'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: '80eb84159d6773d8ab7d8730dd82c2a938f8ec36'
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

**Problem:** `src/yapypl/_core/_formats.py` holds only a docstring. The library name and the message formats have no owner in code yet, so no later task can build an error message or a span line through one standard format (Requirement 13.4).

**Approach:** Do task 2 of `.kiro/specs/build-a-pipeline-library-with/tasks.md` (2.1–2.3) as written, and only task 2: first the tests in `tests/_core/test_formats.py`, then `LIBRARY_NAME`, `MessageKind`, the common format, the four specific formats and `quoted` in `_formats.py` as design §8.1 specifies, published from `_core/__init__.py`. Before the tests, bring one sentence of design §8.1 in line with Yuri's decision on log line values. Success signal: step 2.3 passes and the task 2 boxes in `tasks.md` are ticked.

## Boundaries & Constraints

**Always:**
- The seven `context:` files are the authority. Where this plan and they differ, they win: stop the affected change and report.
- Log line values (Yuri's decisions, 2026-11-30): `str.isprintable()` is the test. A value is quoted when it holds a space, `=`, `"`, `\` or a non-printable character. Inside the quotes, `"`, `\`, line feed, carriage return and tab are written as the JSON escapes `\"`, `\\`, `\n`, `\r` and `\t`, and every other non-printable character as `\uXXXX`. The tests show U+2028, U+2029 and U+202E escaped, not raw.
- Design §8.1 (Yuri's decision, 2026-11-30): change only the sentence this rule replaces, and keep the example valid. The new sentence: "A value that contains a space, `=`, `"`, `\` or a non-printable character (one that `str.isprintable()` rejects) is written as a JSON string: in double quotes, with `"`, `\`, line feed, carriage return and tab written as `\"`, `\\`, `\n`, `\r` and `\t`, and every other non-printable character as `\uXXXX`."
- Tests first: write the test file, run it and see it fail because the names are missing, then implement until it passes. Record both outcomes.
- `_core` publishes exactly the eight names of design §3.1, with the signatures of design §8.1, re-exported with same-name aliases (PY-1.2).
- In `_formats.py`, each string that carries meaning is written once, under a name (Requirement 13.1–13.3).
- Tests import the eight names from `yapypl._core`. They spell format text only where that format's owner is under test (Design Notes).
- Every command runs with `--locked`; `uv.lock` stays unchanged.
- If a tool cannot meet a rule, stop and report. Never weaken a rule, suppress a finding or add an ignore.
- Tick the task 2 boxes only after V and the Requirement 13 review have passed.
- One local commit at the end. No push.

**Never:**
- Work of tasks 3–13: code in any other file of `src/` or `tests/` (no `conftest.py`, no `stubs.py`), anything under `examples/`.
- A producer of a message: no text of design §8.3, no `LineField`, no printing or logging.
- Checks of a body, a key or a name inside `_core`: the conventions of a body (names through `quoted`, no trailing full stop) belong to the owners of the templates (tasks 6 and 10).
- A file outside design §3.3, or a change to `pyproject.toml`, `uv.lock`, `README.md`, `docs/PROJECT_MAP.md`, `requirements.md`, the steering files or any other part of `design.md`.

## I/O & Edge-Case Matrix

`<INFO>` stands for the common format with kind `INFO`. Values are written here as their characters, not as Python literals.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Common format | `format_message(kind, "body")`, every `MessageKind` | `[` + `LIBRARY_NAME` + `] ` + kind + ` ` + `body` | No error expected |
| Specific formats | `error_message(t)`, `warning_message(t)`, `output_message(t)` | `format_message` with kind `ERROR`, `WARNING`, `OUTPUT` and body `t` | No error expected |
| Log line | `log_line([("role", "processor"), ("stage", 1)])` | `<INFO> role=processor stage=1` | No error expected |
| Plain values | `upper`, `1`, `0.214`, `вопросы`, `it's` | `str(value)`, unchanged | No error expected |
| Value with a space, `=`, `"` or `\` | `two words`, `a=b`, `say "hi"`, `a\b`, `мой вопрос` | `"two words"`, `"a=b"`, `"say \"hi\""`, `"a\\b"`, `"мой вопрос"` | No error expected |
| Value with LF, CR or TAB | `load`, LF, `file`, ESC, `[2J`; CR or TAB between `a` and `b` | `"load\nfile\u001b[2J"`, on one line; `"a\rb"`, `"a\tb"` | No error expected |
| Value with another non-printable character | backspace, form feed, DEL, U+009B, U+2028, U+2029, U+202E, U+00A0 or the lone surrogate U+D800 between `a` and `b` | `"a\u0008b"`, `"a\u000cb"`, `"a\u007fb"`, `"a\u009bb"`, `"a\u2028b"`, `"a\u2029b"`, `"a\u202eb"`, `"a\u00a0b"`, `"a\ud800b"`; no raw character is left | No error expected |
| Non-printable character above U+FFFF | U+E0001 between `a` and `b` | `"a\udb40\udc01b"`, JSON's surrogate pair | No error expected |
| Round trip | every quoted value above | `json.loads` of the written value returns the value, and the whole line is printable | No error expected |
| Empty value | `("span", "")` | `span=` | No error expected |
| Quoted name | `quoted("upper")` | `'upper'` | No error expected |

</frozen-after-approval>

## Code Map

- `.kiro/specs/build-a-pipeline-library-with/design.md` -- §8.1, the bullet **Log line values** (line 506). Its second sentence, from "A value that contains whitespace" to "every control character escaped.", is the one to replace. The sentences around it on that line and the example block stay.
- `src/yapypl/_core/_formats.py` -- one docstring line today. All the code of this task goes here. Keep the docstring.
- `src/yapypl/_core/__init__.py` -- one docstring line. Gets the eight re-exports: `from ._formats import name as name`.
- `tests/_core/test_formats.py` -- does not exist; a decided place (design §3.3, project map). Create.
- `tests/_core/__init__.py`, `tests/__init__.py` -- docstring only. Do not change.
- `src/yapypl/__init__.py` and the 18 other `.py` files of `src/yapypl/` -- docstring only; nothing imports `_core` yet. Do not change.
- `pyproject.toml` -- Ruff (`E`, `W`, `F`, `I`, `N`, `B`, `UP`, `SIM`, `RUF`, `TC`; line length 100), Pyright strict (private use allowed inside `tests/`), three import-linter contracts, pytest with `filterwarnings = ["error"]`. Do not change.
- `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- tick `2`, `2.1`, `2.2` and `2.3` at the end.

## Tasks & Acceptance

**Execution:**
- [x] `.kiro/specs/build-a-pipeline-library-with/design.md` -- replace the one sentence of §8.1 with the new sentence of Boundaries -- the authority states the rule before the code follows it.
- [x] `tests/_core/test_formats.py` -- 2.1: write the tests of the four bullets of task 2.1 and of every row of the I/O matrix. Run `uv run --locked pytest` and see it fail on the missing names -- tests first.
- [x] `src/yapypl/_core/_formats.py` -- 2.2: implement `LIBRARY_NAME`, `MessageKind`, `format_message`, `error_message`, `warning_message`, `log_line`, `output_message` and `quoted` as design §8.1 specifies -- the one owner of the name and the formats.
- [x] `src/yapypl/_core/__init__.py` -- 2.2: re-export the eight names -- the published interface of `_core` (design §3.1).
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- 2.3: run V, review the change against Requirement 13, then tick `2` and `2.1`–`2.3`.

**Acceptance Criteria:**
- Given the design sentence is replaced, when `git diff --numstat` runs on `design.md`, then it shows 1 line added and 1 removed, and the example `[yapypl] INFO span="load\nfile\u001b[2J" duration_ms=0.210` is not in the diff.
- Given the test file is written and `_formats.py` is still a docstring, when `uv run --locked pytest` runs, then it fails because the names cannot be imported from `yapypl._core`.
- Given the finished change, when the five commands of V run from the repository root, then each exits with code 0 and `lint-imports` reports 3 contracts kept and 0 broken.
- Given the finished change, when `git status --short --untracked-files=all` runs before the commit, then it shows only the five files of Execution and `_bmad-output/`; `uv.lock` is not among them.
- Given `_formats.py`, when its string literals are listed, then each one that carries meaning appears once, under a name.
- Given the test file, when it is searched, then it imports only from `yapypl._core`, pytest and the standard library, and holds no label of `MessageKind` and no copy of the library name.

## Implementation Notes

- Implemented by one subagent on 2026-11-30. The orchestrating session then read the whole diff and reran the commands of Verification on the finished tree; the results below are from that rerun unless a line says otherwise.
- Before the plan was locked, the orchestrating session found six raw non-printable characters in it (U+2028 twice, U+2029, U+202E, U+00A0 and U+E0001): two cells of the I/O matrix and one design note. The file-writing tool had decoded the escape text into the characters. They were replaced with the escape text that was meant; the rule did not change.
- Tests first, as the implementer observed and reported (not rerun): `uv run --locked pytest` before 2.2 exited with code 2, `ImportError: cannot import name 'LIBRARY_NAME' from 'yapypl._core'`.
- Rerun on the finished tree: `git diff --numstat` on `design.md` gives `1 1`; `ruff format --check` reports 27 files already formatted; `ruff check` passes; Pyright reports 0 errors and prints that `examples` does not exist; `lint-imports` reports 27 files, 2 dependencies, 3 contracts kept, 0 broken; pytest reports 56 passed.
- Matrix audit: every row of the I/O matrix has a test that ran and passed in that pytest run.
- One test beyond the matrix: `test_message_kind_label_is_the_name_of_the_kind` checks that each label is the name of its member. It pins the labels of D4 without writing one.
- `Iterable` and `Iterator` are imported under `TYPE_CHECKING` in `_formats.py`, as Ruff's `TC` rules ask and as D5 does for `ReadableSpan`.
- The example line of design §8.1 is a context line of the default diff of `design.md`: unchanged, as the first acceptance criterion means.
- No raw non-printable character is in `_formats.py`, `test_formats.py` or `design.md` (scan by the orchestrating session; the implementer scanned all five files).
- `tests/_core/test_formats.py` is marked intent-to-add (`git add --intent-to-add`), so that the diff since the baseline includes it. Nothing else is staged.
- Requirement 13 review and the manual checks, done by the orchestrating session on the diff since the baseline. The implementer reported the same outcome before it ticked the boxes.
  - `_formats.py`: every literal that carries meaning is written once, as a constant, as an enum value or inside its one formatting function (`format_message`, `quoted`, `_code_unit_escapes`). The space and the `=` are named once and used both as separators and as reasons to quote. The module produces no message of its own.
  - `test_formats.py`: no kind label and no copy of the library name. Format text is spelled only as a pin of an owner's own format: the common format once, the bodies of `log_line`, and the result of `quoted`.
  - `_core/__init__.py` re-exports exactly the eight names of design §3.1, and the six signatures match design §8.1.
  - Design §8.1: the new sentence equals the sentence of Boundaries and the example is unchanged. A search of `.kiro/`, `README.md`, `docs/`, `src/` and `tests/` for `json.dumps`, `control character` and `ensure_ascii` finds nothing, so no other place states the old rule.

## Plan Change Log

## Review Triage Log

**Pass 1, 2026-11-30, quick lens.** Verdicts: high 0, medium 0, low 2, false 1, maybe-false 0. No patch, no defer, no loopback.

| # | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- |
| 1 | Acceptance criterion 1 says the example of design §8.1 "is not in the diff", but the default diff of `design.md` holds it as a context line. | low | reject | True of the wording only. `git diff -U0` since the baseline shows one changed line, 506, and the example is not in it: the example is unchanged, which is what the criterion means. The finding is about this plan's wording and names no defect in the change. |
| 2 | The task 2 boxes are ticked, and the plan records no outcome of the Requirement 13 review or of the three manual checks. | low | reject; record added | The review ran before the boxes were ticked: the implementer's report states its Requirement 13 review and its check of the names and signatures. Only the record in this plan was missing. The orchestrating session reviewed the diff itself and wrote the outcome into Implementation Notes. The reviewer's own inspection found all three checks satisfied. No defect in the change. |
| 3 | Acceptance criteria 2 and 3 cannot be verified by inspection; they rest on recorded results. | false | reject | No defect is claimed. The orchestrating session reran the five commands of V on the finished tree; the results are in Implementation Notes. The failing run before 2.2 is the implementer's observation and is recorded as such. |

## Design Notes

- **Writing `\uXXXX`.** Four lowercase hex digits, as the design's `\u001b`. `json.dumps(character)` does not fit: it writes backspace and form feed as `\b` and `\f`. One escape per UTF-16 code unit also covers a character above U+FFFF and a lone surrogate (probe on CPython 3.14.5, every row of the matrix):

  ```python
  encoded = character.encode("utf-16-be", "surrogatepass")
  units = (int.from_bytes(encoded[i : i + 2]) for i in range(0, len(encoded), 2))
  "".join(f"\\u{unit:04x}" for unit in units)
  ```

- **Where tests spell format text.** The test of `format_message` builds its expected text from `LIBRARY_NAME`, the kind and the body, as task 2.1 words it; this is the one pin of the common format. Every other test compares with `format_message(kind, expected_body)`, so the prefix and the label are not repeated. The expected bodies of `log_line` and the result of `quoted` are pins of those owners' formats, taken from the I/O matrix.
- **`MessageKind` without label literals.** Check that its members are exactly `ERROR`, `WARNING`, `INFO` and `OUTPUT`, by attribute.
- **Separators have two roles.** The `=` and the space of a log line are also the reason a value with `=` or a space is quoted. Name each once in `_formats.py` and use the name in both roles.
- **Keys** are the library's own field names (`LineField`, task 11). They are written as given.
- **No special case** for no fields or an empty body: the common format applies as written. No producer does this.
- **Non-printable characters in source files.** No file of this change may hold a raw non-printable character: after writing a file, check that every character of it except the line feed is printable. The file-writing tools of this environment can turn a `\u` escape of four hex digits into the character itself (seen on 2026-11-30 with U+2028, U+2029, U+202E, U+00A0 and a surrogate pair), while a doubled backslash is kept as written. So write a test input by its name, as in `"\N{LINE SEPARATOR}"`, or with `chr(0x2028)`, and write expected text with a doubled backslash in an ordinary string, never in a raw string and never as a single-backslash escape such as `"\u2028"`.

## Verification

**Commands** (from the repository root, without `cd`):
- `git -C /Users/lissdx/dev/ai-engineering/yapypl diff --numstat -- .kiro/specs/build-a-pipeline-library-with/design.md` after the design edit -- expected: `1 1`.
- `uv run --locked pytest` after 2.1 and before 2.2 -- expected: a non-zero exit, an import error for the names of `yapypl._core`.
- `uv run --locked ruff format --check` -- expected: exit 0, 27 files already formatted.
- `uv run --locked ruff check` -- expected: exit 0.
- `uv run --locked pyright` -- expected: exit 0, 0 errors. It still prints that `examples` does not exist; the folder comes with task 12.
- `uv run --locked lint-imports` -- expected: exit 0, 3 contracts kept, 0 broken.
- `uv run --locked pytest` -- expected: exit 0, every test passes.
- `git -C /Users/lissdx/dev/ai-engineering/yapypl status --short --untracked-files=all` -- expected: the five files of Execution and `_bmad-output/`.

**Manual checks:**
- Requirement 13 (the review step of V): every meaningful string of `_formats.py` is named once by its owner (design §8.2), and the tests use the owners' names.
- The eight published names of `_core/__init__.py` against design §3.1, and the signatures against design §8.1.
- Design §8.1 after the edit: the new sentence, the unchanged example, and the rule of this plan say the same.
