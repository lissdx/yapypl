---
title: 'Task 5: Envelope, Producer and Consumer in _stage'
type: feature
ticket: ''
created: '2026-11-30'
status: built
baseline_revision: 'f5f459b7d4782763f5c84455bc1c98ad4049c456'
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

**Problem:** `_stage/_envelope.py`, `_producer.py` and `_consumer.py` hold only docstrings. The stage tasks 6–9 have no envelope to carry a message's trace context and index, and no stream ends to send and receive through.

**Approach:** Do task 5 of `.kiro/specs/build-a-pipeline-library-with/tasks.md` (5.1–5.3) as written, and only task 5: first `tests/_stage/test_producer_consumer.py`, then design §6.2's `Envelope`, `Producer` and `Consumer`. Success signal: step 5.3 (V) passes and the task 5 boxes in `tasks.md` are ticked.

## Boundaries & Constraints

**Always:**
- The seven `context:` files are the authority. Where this plan and they differ, they win: stop the affected change and report.
- Tests first: write the test file, run pytest and see it fail because the three classes cannot be imported, then implement until it passes. Record both outcomes.
- The shapes of design §6.2 exactly: `Envelope` is a `@dataclass(frozen=True, slots=True)` with `message: Message`, `carrier: Mapping[str, str]`, `message_index: int` and `with_message`; `Producer(send)` has `async send(envelope)` and `close()`; `Consumer(receive)` has `__aiter__()` and `close()`. No other public method or attribute.
- Only `_producer.py` and `_consumer.py` import `anyio`. `_envelope.py` imports `Message` from the package `.._handler`; `_producer.py` and `_consumer.py` import `Envelope` from `._envelope` (PY-2.8).
- The tests import the three classes from their private files (`yapypl._stage._envelope`, `._producer`, `._consumer`), because task 6.3 publishes them. They build each stream with `anyio.create_memory_object_stream[Envelope](0)` and close both ends in every test.
- No `# type: ignore`, `# noqa`, warning filter or other suppression. Every command runs with `--locked`; `uv.lock` stays unchanged.
- Tick the task 5 boxes only after V and the Requirement 13 review have passed. One local commit at the end. No push.

**Never:**
- Work of later tasks: any change to `src/yapypl/_stage/__init__.py` (publishing is task 6.3); `_control.py`, `_stage.py` or any stage class (tasks 6–9); creating streams in production code (`_pipeline.py`, task 10).
- Reading, copying or changing a carrier or a message: the envelope passes both on as given.
- A buffer, queue, clone, timeout, exception translation or extra method in `Producer` or `Consumer`.
- A change to `tests/conftest.py`, `tests/stubs.py`, `pyproject.toml`, `uv.lock`, `README.md`, `docs/PROJECT_MAP.md`, the spec or the steering files; a file outside design §3.3.

## I/O & Edge-Case Matrix

"A pair" means a `Producer` and a `Consumer` over the two ends of one stream with no buffer.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Send waits | a pair; a task sends one envelope; all tasks blocked | the send has not returned; after the consumer takes one envelope, the send returns, and the envelope taken is the sent object | No error expected |
| Order | a pair; three envelopes sent, then the producer closes; the consumer iterates with `async for` | the same three objects, in send order; the loop ends | No error expected |
| End of input | a pair; the producer closes without sending | the `async for` body never runs and the loop ends | No error expected |
| with_message | an envelope with message `m1`, carrier `c`, index 3; `with_message(m2)` | a new envelope whose message is `m2`, whose carrier is `c` (same object) and whose index is 3; the original still holds `m1` | No error expected |
| Frozen | assigning a field of an envelope | the envelope is unchanged | `dataclasses.FrozenInstanceError` |
| Consumer closed | a pair; the consumer closes, then the producer sends | the send fails at once instead of waiting | AnyIO's `BrokenResourceError`, passed through unchanged |

</frozen-after-approval>

## Code Map

- `src/yapypl/_stage/_envelope.py`, `_producer.py`, `_consumer.py` -- docstring only. Get `Envelope`, `Producer`, `Consumer`.
- `src/yapypl/_stage/__init__.py` -- docstring only. Do not change.
- `src/yapypl/_handler/__init__.py` -- publishes `Message`; import it as `from .._handler import Message`.
- `tests/_stage/test_producer_consumer.py` -- does not exist; a decided place. Create. It may import the three private files, `..stubs` (`StubMessage`), `anyio`, `pytest` and the standard library.
- `tests/conftest.py` -- the `anyio_backend` fixture (`"asyncio"`). Do not change.
- AnyIO 4.16.0 (pinned): `create_memory_object_stream[T](n)` returns `(MemoryObjectSendStream[T], MemoryObjectReceiveStream[T])` from `anyio.streams.memory`. A receive stream is its own async iterator, and its `__anext__` turns `EndOfStream` into `StopAsyncIteration`. Both ends have a synchronous `close()`. An end that is garbage-collected unclosed emits `ResourceWarning`, which pytest's `filterwarnings = ["error"]` turns into a failure. A `send` after every receive end is closed raises `anyio.BrokenResourceError`. `anyio.wait_all_tasks_blocked()` makes "the send is still waiting" deterministic.
- House style: `src/yapypl/_tracing/_spans.py`, `tests/_tracing/test_spans.py` (module docstring, one-line docstrings, annotation-only imports under `TYPE_CHECKING`, named test constants).
- `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- tick `5` and `5.1`–`5.3` at the end.

## Tasks & Acceptance

**Execution:**
- [x] `tests/_stage/test_producer_consumer.py` -- 5.1: one test or more for each bullet of task 5.1 and each row of the I/O matrix; then run `uv run --locked pytest` and see it fail on the missing classes.
- [x] `src/yapypl/_stage/_envelope.py`, `_producer.py`, `_consumer.py` -- 5.2: implement design §6.2 -- the envelope and the only code of `_stage` that touches the AnyIO stream API (D2).
- [x] `.kiro/specs/build-a-pipeline-library-with/tasks.md` -- 5.3: run V, review against Requirement 13, tick `5` and `5.1`–`5.3`.

**Acceptance Criteria:**
- Given the test file and the docstring-only `_stage` files, when `uv run --locked pytest` runs, then it fails because `Envelope`, `Producer` or `Consumer` cannot be imported.
- Given the finished change, when the five commands of V run, then each exits with code 0, `lint-imports` reports 3 contracts kept and 0 broken, and pytest passes the 189 earlier tests too.
- Given `src/yapypl/_stage/`, when it is searched for `anyio`, then only `_producer.py` and `_consumer.py` match, and `__init__.py` is still docstring only.
- Given the finished change, when `git status --short --untracked-files=all` runs before the commit, then it shows only the five files of Execution and `_bmad-output/`.

## Implementation Notes

- Red run (after 5.1, before 5.2): `uv run --locked pytest` exited 2, collection error `ImportError: cannot import name 'Consumer' from 'yapypl._stage._consumer'`, 189 earlier tests collected.
- Green run: `uv run --locked pytest` exited 0, 197 passed (189 earlier + 8 new: 4 stream tests, `with_message`, and the frozen test once per field).
- Pyright reported names bound inside `async with anyio.create_task_group()` as possibly unbound. The send-waits and closed-consumer tests therefore assert inside the task group: a failed assertion there cancels the waiting send, so neither test can hang. The order test fills a list created before the group.
- Mutation check: with `Consumer.close` made a no-op, the closed-consumer test failed in 0.23 s (no hang); the change was reverted.
- `Envelope` imports `Message` and `Mapping` under `TYPE_CHECKING` only (house style). Python 3.14's lazy annotations keep the dataclass working; `typing.get_type_hints(Envelope)` would need those names at runtime, and nothing calls it.
- Orchestrator's account. The notes above were written by the implementer, a subagent of this bmad-build run that saw only the plan. It ran no `git add` or `git commit`. The orchestrating session read the whole diff since the baseline and ran the five commands of V on that tree. Each exited with code 0:
  - `ruff format --check`: 32 files already formatted.
  - `ruff check`: passed.
  - Pyright: 0 errors; it prints that `examples` does not exist.
  - `lint-imports`: 32 files and 22 dependencies analysed, 3 contracts kept, 0 broken.
  - pytest: 197 passed.
  
  Searching `src/yapypl/_stage/` for `anyio` matches only `_producer.py` and `_consumer.py`. No suppression comment is in `src/yapypl/_stage/` or `tests/_stage/`. `_stage/__init__.py` and `uv.lock` are unchanged.
- Matrix audit: each of the six rows has a covering test that ran and passed (8 new tests, none skipped). The rows map to these tests:
  - send waits: `test_a_send_waits_until_the_consumer_takes_the_envelope`;
  - order: `test_the_consumer_gives_the_envelopes_in_send_order_and_ends_when_the_producer_closes`;
  - end of input: `test_closing_the_producer_without_a_send_ends_the_consumer_loop`;
  - with_message: `test_with_message_gives_a_new_envelope_with_the_same_carrier_and_message_index`;
  - frozen: `test_an_envelope_is_frozen`, once per field;
  - consumer closed: `test_a_send_after_the_consumer_closes_fails_at_once_with_the_anyio_error`.
- Requirement 13 review, by the orchestrating session:
  - The three source files hold no string apart from docstrings.
  - The test's literals are test input data, which Requirement 13.8 exempts: the message texts and the carrier entry. The buffer size and the message index are named constants. No literal equals a value that an owner names: no attribute key, role, method, span name or W3C field name.
- After review pass 1, the implementer applied the two patches of the triage log:
  - The send-waits test now asserts `send.error is None` before the blocking `anext`.
  - The `Envelope` docstring now says that the envelope itself neither reads nor changes the message or the carrier. It calls `message_index` "the index of the outer span's feeder message".
  
  The implementer ran the 8 tests of `test_producer_consumer.py`. The orchestrating session then reran the five commands of V on the patched tree, with the same results as above: 32 formatted, lint passes, 0 Pyright errors, 3 contracts kept, 197 passed. The diff file was rewritten.

## Plan Change Log

## Review Triage Log

**Pass 1, 2026-11-30, quick lens.** Verdicts: high 0, medium 0, low 3, false 1, maybe-false 0. Two patches, two rejects, no defer, no loopback.

| # | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- |
| 1 | `test_a_send_waits_until_the_consumer_takes_the_envelope` hangs instead of failing when `Producer.send` fails at once: `Send.run` stores the exception, `assert not send.returned` passes, and `await anext(aiter(consumer))` waits forever, because the fixture keeps the send end open. | low | patch | Real: `send.error is None` is checked only after the blocking `anext`, and no pytest timeout is configured. Fix, a direct correction: assert `send.error is None` before the `anext`. |
| 2 | The order test and the end-of-input test hang instead of failing if `Producer.close` stops ending the consumer's loop. | low | reject | Real: the `async for` and the comprehension wait on `receive()` with the send end open. But `Producer.close` is a one-line pass-through that no planned task changes, so nobody is likely to meet this. The only fix is a guard, a timeout constant and a `fail_after` around both loops, which is more than a direct correction. A hang still reveals the defect. |
| 3 | The `Envelope` docstring says "The library reads neither the message nor the carrier", and that the index is that of "the feeder message that opened" the outer span. | low | patch | Real: design §6.4 has every later stage read the carrier through `parent_context(envelope.carrier)`, and design §6.3 has the feeder stage, not the message, open the outer span. A task 6–9 implementer reading this docstring could take the carrier as off-limits to stage code. Fix, a direct correction: the envelope itself neither reads nor changes the message or the carrier, and the index is that of the outer span's feeder message (design §6.2). |
| 4 | No observed result is recorded for `ruff format --check`, `ruff check`, `lint-imports` or the Requirement 13 review, so the V criterion and the 5.3 tick cannot be confirmed. | false | reject | The orchestrating session ran all five V commands on the implemented tree, and each exited 0: 32 files already formatted; `ruff check` passed; Pyright reported 0 errors; `lint-imports` analysed 32 files and 22 dependencies, with 3 contracts kept and 0 broken; pytest reported 197 passed. It also did the Requirement 13 review. The results are recorded under Implementation Notes. The finding names a gap in the plan's record, not a defect in the code. |

## Design Notes

- **`Consumer.__aiter__` returns the wrapped receive stream**, typed `AsyncIterator[Envelope]`. AnyIO's receive stream already iterates until the end of the stream, so an async generator would only add finalisation on an early exit. Stage code sees only `AsyncIterator[Envelope]`.

  ```python
  def __aiter__(self) -> AsyncIterator[Envelope]:
      """Iterate over the envelopes until the previous stage closes its producer."""
      return self._receive
  ```

- **AnyIO's exceptions pass through unchanged.** How a stage reacts to a closed or cancelled stream is task 6's decision (design §6.1).
- **`with_message`** returns a new `Envelope` with the given message and the same carrier object and index; the carrier is shared, not copied, because no code changes it.
- **The commit** is made by the orchestrating bmad-build session after review. The implementer runs no `git add` or `git commit`.
- **The test's stream pair** comes from a fixture in the test file that creates both ends with a named buffer-size constant of 0 and closes both at teardown. It stays local: design §11 gives `conftest.py` only the backend and the span exporter.

## Verification

**Commands** (from the repository root, without `cd`):
- `uv run --locked pytest` after 5.1, before 5.2 -- expected: non-zero exit, an import error for `yapypl._stage`'s private files.
- `uv run --locked ruff format --check` -- expected: exit 0, 32 files already formatted.
- `uv run --locked ruff check` -- expected: exit 0.
- `uv run --locked pyright` -- expected: exit 0, 0 errors (it still prints that `examples` does not exist).
- `uv run --locked lint-imports` -- expected: exit 0, 3 contracts kept, 0 broken.
- `uv run --locked pytest` -- expected: exit 0, all pass, the 189 earlier tests among them.
- `git -C /Users/lissdx/dev/ai-engineering/yapypl status --short --untracked-files=all` -- expected: the five files of Execution and `_bmad-output/`.

**Manual checks:**
- Requirement 13: the three new source files hold no meaningful string; the test file writes no literal that an owner names.
- The signatures against design §6.2.
