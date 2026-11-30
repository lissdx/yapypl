---
title: 'Task 3: Handler contracts in _handler'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: '5687094819fee9cf7980cdfe2c0ee302e0043804'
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

**Problem:** `src/yapypl/_handler/_handler.py` holds only a docstring. The contracts an application implements (the message base, the four handler bases, the roles and the methods) have no owner in code, and the tests have no stub messages or handlers, so the stage and pipeline tasks cannot start.

**Approach:** Do task 3 of `.kiro/specs/build-a-pipeline-library-with/tasks.md` (3.1–3.4) as written, and only task 3: first the tests in `tests/_handler/test_handler.py` and the stubs in `tests/stubs.py`, then the types of design §4.2 in `_handler.py`, published from `_handler/__init__.py`. Success signal: step 3.4 passes and the task 3 boxes in `tasks.md` are ticked.

## Boundaries & Constraints

**Always:**
- The seven `context:` files are the authority. Where this plan and they differ, they win: stop the affected change and report.
- Tests first: write the test file and the stubs, run the tests and see them fail because the names are missing from `yapypl._handler`, then implement until they pass. Record both outcomes.
- `_handler` publishes exactly the eight names of design §3.1, with the shapes of design §4.2, re-exported with same-name aliases (PY-1.2).
- `role` comes from the base class and is never a constructor parameter. `name` and `description` are required keyword-only arguments.
- In `_handler.py` each role value and each method value is written once, in its enum. The tests and the stubs use the members of `HandlerRole` and `HandlerMethod`, never a copy of a value (Requirement 13.7).
- A call that a test expects to fail is written so that Pyright accepts the test. No `# type: ignore`, no `# noqa`, no other suppression.
- Every stub handler takes `name` and `description` as required keyword-only arguments, without defaults, and passes them to `super().__init__`.
- A stub that waits has a bounded wait, so that no test run can hang.
- Every command runs with `--locked`; `uv.lock` stays unchanged.
- If a tool cannot meet a rule, stop and report. Never weaken a rule or add an ignore.
- Tick the task 3 boxes only after V and the Requirement 13 review have passed.
- One local commit at the end. No push.

**Never:**
- Work of tasks 4–13: `tests/conftest.py`, any other file of `src/` or `tests/`, anything under `examples/`, and the re-export from `src/yapypl/__init__.py` (task 10.3).
- A check of an empty name, an empty description or a duplicate name in `_handler`: `Pipeline.add_*` owns it (Requirement 1.6, task 10).
- Code in `_handler` that reads an attribute of a message (Requirement 2.9), builds a message text, or imports another module of `yapypl`.
- Stub features of later tasks: recording of threads or spans, OpenTelemetry imports, `async` code. A later task adds to `tests/stubs.py` what it needs.
- Tests of the stubs' own raising and blocking behaviour: `tasks.md` asks for none, and tasks 6–10 exercise it.
- A file outside design §3.3, or a change to `pyproject.toml`, `uv.lock`, `README.md`, `docs/PROJECT_MAP.md`, `requirements.md`, `design.md` or the steering files.

## I/O & Edge-Case Matrix

"Every stub handler" means all nine of `tests/stubs.py`. The rows from "Feeder" on use the four basic stubs.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Role | every stub handler, created with a name and a description | `role` equals the `HandlerRole` member of its base class and is a `str` | No error expected |
| Name and description | the same handlers | `name` and `description` return the given strings | No error expected |
| No name, or no description | a stub handler created without one of them | no handler | `TypeError` |
| Positional name and description | a stub handler created with both as positional arguments | no handler | `TypeError` |
| Role given | a stub handler created with `role=` as well | no handler | `TypeError` |
| Abstract base | each of the four bases, created directly with a name and a description | no handler | `TypeError` |
| Abstract methods | the abstract methods of each base | feeder: `PRODUCE`; processor and splitter: `HANDLE`; collector: `HANDLE` and `FINISH`. Each is a plain function, not a coroutine function | No error expected |
| Roles and methods | `HandlerRole`, `HandlerMethod` | exactly `FEEDER`, `PROCESSOR`, `SPLITTER`, `COLLECTOR` and exactly `PRODUCE`, `HANDLE`, `FINISH`, in this order; each value is its member's name in lower case | No error expected |
| Message | the stub message | an instance of `Message`; it cannot be changed after creation | `FrozenInstanceError` on assignment |
| Feeder | the list feeder with three messages; with none | `produce()` returns an iterator that gives the three messages in order, one for each `next()`; an iterator that gives nothing | No error expected |
| Processor | the upper-case processor, a message with the text `hello` | one message with the text `HELLO` | No error expected |
| Splitter | the word splitter, a message with the text `two words`; with an empty text | a sequence of two messages, `two` then `words`; an empty sequence | No error expected |
| Collector | the list collector after `handle(a)` and `handle(b)`; with no `handle()` call | each `handle()` returns `None`; `finish()` returns `[a, b]`; `finish()` returns `[]` | No error expected |

</frozen-after-approval>

## Code Map

- `src/yapypl/_handler/_handler.py` -- one docstring line today. All the production code of this task goes here. Keep the docstring.
- `src/yapypl/_handler/__init__.py` -- one docstring line. Gets the eight re-exports: `from ._handler import name as name`.
- `tests/_handler/test_handler.py` -- does not exist; a decided place (design §3.3). Create. It imports from `yapypl._handler` and, relatively, from `..stubs` (design §11).
- `tests/stubs.py` -- does not exist; a decided place. Create. It imports from `yapypl._handler`: the public `yapypl` publishes these names only in task 10.
- `tests/_handler/__init__.py`, `tests/__init__.py` -- docstring only. Do not change.
- `src/yapypl/_core/_formats.py`, `tests/_core/test_formats.py` -- the house style to follow: a module docstring, a one-line docstring on each definition, annotation-only imports in a `TYPE_CHECKING` block (Ruff `TC`), named test constants, `pytest.mark.parametrize`. `_handler` does not import `_core`.
- `src/yapypl/__init__.py` and the other `.py` files of `src/yapypl/` -- docstring only; nothing imports `_handler` yet. Do not change.
- `pyproject.toml` -- Ruff (`E`, `W`, `F`, `I`, `N`, `B`, `UP`, `SIM`, `RUF`, `TC`; line length 100), Pyright strict (private use allowed inside `tests/`), three import-linter contracts, pytest with `filterwarnings = ["error"]`. Do not change.
- `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- tick `3` and `3.1`–`3.4` at the end.

## Tasks & Acceptance

**Execution:**
- [x] `tests/_handler/test_handler.py` -- 3.1: write the tests of the four bullets of task 3.1 and of every row of the I/O matrix -- tests first; the file covers Requirements 2.1–2.10 (design §11).
- [x] `tests/stubs.py` -- 3.2: write the frozen stub message and the nine stub handlers of Design Notes. Then run `uv run --locked pytest` and see it fail on the missing names -- the messages and handlers of every later test.
- [x] `src/yapypl/_handler/_handler.py` -- 3.3: implement `Message`, `HandlerRole`, `HandlerMethod`, `Handler` and the four generic bases as design §4.2 specifies. The docstring of each of the four bases says that a subclass with its own `__init__` calls `super().__init__(name=..., description=...)` -- the one owner of the contracts.
- [x] `src/yapypl/_handler/__init__.py` -- 3.3: re-export the eight names -- the published interface of `_handler` (design §3.1).
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- 3.4: run V, review the change against Requirement 13, then tick `3` and `3.1`–`3.4`.

**Acceptance Criteria:**
- Given the test file and the stubs are written and `_handler.py` is still a docstring, when `uv run --locked pytest` runs, then it fails because the names cannot be imported from `yapypl._handler`.
- Given the finished change, when the five commands of V run from the repository root, then each exits with code 0 and `lint-imports` reports 3 contracts kept and 0 broken.
- Given the finished change, when `git status --short --untracked-files=all` runs before the commit, then it shows only the five files of Execution and `_bmad-output/`; `uv.lock` is not among them.
- Given `_handler.py`, when its string literals outside docstrings are listed, then they are the four role values and the three method values, each once.
- Given `tests/stubs.py` and `tests/_handler/test_handler.py`, when they are searched, then no string literal equals a role value or a method value, no suppression comment is found, and the imports come only from `yapypl._handler`, `..stubs`, pytest and the standard library.
- Given the docstrings of the four bases, when they are read, then each states the `super().__init__(name=..., description=...)` rule.

## Implementation Notes

- Implemented by one subagent on 2026-11-30. The orchestrating session then read the whole diff since the baseline and reran the commands of Verification on the finished tree; the results below are from that rerun unless a line says otherwise.
- Tests first, as the implementer observed and reported (not rerun): `uv run --locked pytest` before 3.3 exited with code 2, `ImportError: cannot import name 'CollectorHandler' from 'yapypl._handler'`.
- Rerun on the finished tree: `ruff format --check` reports 29 files already formatted; `ruff check` passes; Pyright reports 0 errors and prints that `examples` does not exist; `lint-imports` reports 29 files, 6 dependencies, 3 contracts kept, 0 broken; pytest reports 152 passed, 96 new and the 56 of task 2.
- Matrix audit: every row of the I/O matrix has a test that ran and passed in that pytest run. The rows about every stub handler run for all nine stubs.
- `UpperProcessor` and `WordSplitter` have no `__init__` of their own. They inherit `Handler.__init__`, so they take `name` and `description` as required keyword-only arguments without defaults, and the constructor tests reach `Handler.__init__` itself through them. The Always rule says that every stub "passes them to `super().__init__`"; these two have no constructor of their own to pass them from. The other seven stubs define `__init__` and call `super().__init__(name=..., description=...)`.
- The raising variants and the blocking feeder are subclasses of the basic stubs. `_RaisingCall` is a private helper of `tests/stubs.py`: it counts the calls of one method and raises in the chosen call. The four raising stubs use it.
- The repository has no test of the stubs' raising and blocking behaviour, as Never says. The orchestrating session checked it once with a scratch script outside the repository:
  - `RaisingFeeder` with three messages raises its own exception in step 0, 1, 2 or 3, after that many messages; step 3 is the exhausting step. With index 4 it is exhausted without raising.
  - `RaisingProcessor` and `RaisingSplitter` with index 1 raise in call 1 only; calls 0 and 2 behave as the basic stub.
  - `RaisingCollector` with `HANDLE` and index 1 raises in `handle()` call 1 only, and `finish()` returns the two kept messages. With `FINISH` and index 0, no `handle()` raises and `finish()` raises.
  - `BlockingFeeder` sets `entered`, stays in its first step until `release` is set, then gives its messages. With the wait shortened to 0.05 s and no release, the step ends with `TimeoutError`; the 5-second constant itself was not waited out.
- Forms that strict Pyright needs in the tests, beyond the sketches of Design Notes: the check that the three fields are strings runs over a `list[object]`, and the check that a stub message is a `Message` takes its message as an `object` parameter. Pyright reports an `isinstance` whose answer it already knows. No suppression is used.
- `tests/_handler/test_handler.py` and `tests/stubs.py` are marked intent-to-add (`git add --intent-to-add`), so that the diff since the baseline includes them. Nothing else is staged.
- Requirement 13 review and the manual checks, done by the orchestrating session on the diff since the baseline. The implementer reported the same outcome before it ticked the boxes.
  - `_handler.py`: its string literals outside docstrings are the four role values and the three method values, each once, in its enum. The module builds no message, imports nothing from `yapypl`, reads no message attribute and checks no name or description.
  - `tests/stubs.py` and `tests/_handler/test_handler.py`: no string literal equals a role value or a method value, and no suppression comment is there. The imports come only from `yapypl._handler`, `..stubs`, pytest and the standard library. The enum values are pinned with `value == name.lower()`, and the method values are tied to the real methods through `__abstractmethods__` and `getattr(base, method)`.
  - `_handler/__init__.py` re-exports exactly the eight names of design §3.1, and the shapes match design §4.2: the type parameters and their bounds, the return types, `_role: ClassVar[HandlerRole]`, the keyword-only constructor and the three `str` properties.
  - The docstring of each of the four bases states the `super().__init__(name=..., description=...)` rule.
- After review pass 1 the implementer reworded the docstring of `CollectorHandler.finish` (row 2 of the triage log) and reran the 96 tests of `tests/_handler/test_handler.py`. The orchestrating session then reran the five commands of V on the patched tree: 29 files already formatted, `ruff check` passes, Pyright reports 0 errors, `lint-imports` reports 3 contracts kept and 0 broken, pytest reports 152 passed.

## Plan Change Log

## Review Triage Log

**Pass 1, 2026-11-30, quick lens.** Verdicts: high 0, medium 1, low 1, false 0, maybe-false 0. One patch, no defer, no loopback.

| # | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- |
| 1 | `tests/stubs.py`: `UpperProcessor` and `WordSplitter` define no `__init__`, so they do not "pass" `name` and `description` to `super().__init__`, as the letter of an Always rule asks of every stub. | low | reject; reported to Yuri | True of the wording only. Both stubs inherit `Handler.__init__`, so the two arguments reach it directly: the tests read both back for all nine stubs, and the calls without a name, without a description, with positional arguments and with `role=` raise `TypeError` for these two as well. Design §4.2 asks for the call only from a subclass that defines its own `__init__`. No test and no later consumer behaves differently. The fix would add two constructors that only pass the arguments on, and then no constructor test would reach `Handler.__init__` itself: a default added to it would go unnoticed. The frozen rule is unchanged; the deviation from its letter is named in the final report. |
| 2 | `src/yapypl/_handler/_handler.py`: the docstring of `CollectorHandler.finish` said "the library calls it once, after the last message", a guarantee the spec does not give. | medium | patch | Real. Requirement 4.1 and design §6.4 and §9: `finish()` is not called after a failed handler call or a cancelled run. Requirement 3.9: it is called also when there was no message. An application author reads this docstring on the base class and could put clean-up in `finish()` that a failed run then skips. The implementer reworded only this docstring: the library calls `finish()` once when the input has ended, also when there was no message, and does not call it when the run has failed or was cancelled. The five commands of V were rerun on the patched tree: each exits with code 0, 3 contracts kept, 152 tests passed. The diff file was rewritten. |

## Design Notes

- **Probe, 2026-11-30, pinned Ruff and Pyright (strict).** The shape of design §4.2, written with the type parameter syntax of design §4.2 (`class FeederHandler[OutT: Message](Handler)`), passes both, with the tests sketched below. Keep `_role: ClassVar[HandlerRole]` in `Handler` as the design writes it: `Handler` is an `ABC` with no abstract method of its own.
- **`role`** returns the base class's `_role`. The member is a `str`, so the return type `str` holds; compare it with `==`.
- **Calls that must fail.** Pyright rejects a direct call with a missing or an unknown argument, and a direct call of an abstract class. Make the call through a name typed `Callable[..., Handler]`; Pyright accepts it and Python raises `TypeError`:

  ```python
  CREATORS: list[Callable[..., Handler]] = [partial(ListFeeder, MESSAGES), UpperProcessor, ...]

  def test_a_handler_needs_a_name(create: Callable[..., Handler]) -> None:
      with pytest.raises(TypeError):
          create(description=DESCRIPTION)
  ```

- **The frozen message.** Pyright also rejects a direct assignment to a field of a frozen dataclass. Assign with `setattr`, taking the field name from `dataclasses.fields(StubMessage)`.
- **Pins without a copy of a value.** `value == name.lower()` pins the values of both enums. `FeederHandler.__abstractmethods__ == {HandlerMethod.PRODUCE}` ties each method value to the real method name; reach the method with `getattr(base, method)` for the coroutine check.
- **The stubs** (`tests/stubs.py`). Names and descriptions are test input, given by each test.
  - `StubMessage`: a frozen dataclass with one field, `text: str`.
  - `ListFeeder` (gives the messages it was created with), `UpperProcessor`, `WordSplitter` (splits the text on whitespace) and `ListCollector` (`finish()` returns the messages in arrival order).
  - One raising variant of each role. It takes the 0-based index of the call that raises and the exception instance to raise; the calls before it behave as the basic stub. The index counts calls as `yapypl.call.index` does: steps of the feeder's iterator, or `handle()` calls. The collector's variant also takes the method that raises, `HandlerMethod.HANDLE` or `HandlerMethod.FINISH`.
  - `BlockingFeeder`: its first step sets an `entered` event, waits for a `release` event and then goes on as the list feeder. Both are `threading.Event` attributes a test can reach. A wait that is never released ends with an exception after a fixed time.

## Verification

**Commands** (from the repository root, without `cd`):
- `uv run --locked pytest` after 3.1 and 3.2 and before 3.3 -- expected: a non-zero exit, an import error for the names of `yapypl._handler`.
- `uv run --locked ruff format --check` -- expected: exit 0, 29 files already formatted.
- `uv run --locked ruff check` -- expected: exit 0.
- `uv run --locked pyright` -- expected: exit 0, 0 errors. It still prints that `examples` does not exist; the folder comes with task 12.
- `uv run --locked lint-imports` -- expected: exit 0, 3 contracts kept, 0 broken.
- `uv run --locked pytest` -- expected: exit 0, every test passes, the 56 tests of task 2 among them.
- `git -C /Users/lissdx/dev/ai-engineering/yapypl status --short --untracked-files=all` -- expected: the five files of Execution and `_bmad-output/`.

**Manual checks:**
- Requirement 13 (the review step of V): the role and method values are written once, in their enums (design §8.2), and the tests and stubs use the members.
- The eight published names of `_handler/__init__.py` against design §3.1, and the shapes against design §4.2.
- `_handler.py` imports nothing from `yapypl`, reads no message attribute and checks no name or description.
