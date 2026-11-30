# Requirements: yapypl, a pipeline library with built-in OpenTelemetry tracing

## Introduction

yapypl is a small in-process Python pipeline library. An application builds a linear pipeline of one feeder, any number of processors and splitters, and one collector, then runs it. The stages run concurrently and pass messages through unbuffered streams. Every handler call is traced with OpenTelemetry, so an application that configures an OpenTelemetry SDK sees one trace per message the feeder produces, with that message's path through the stages, without writing any tracing code.

The pipeline model comes from the pipeline package of `rag-chunking-study` (`src/chunking_study/pipeline/`): a builder with `add_*` methods and `run()`, a `Stage` base that is the one place calling a handler, handler calls in worker threads, AnyIO memory object streams with no buffer, and end of input signalled by closing the stream. yapypl keeps that model and adds three things: the splitter stage, built-in tracing, and a single error type for a failed run.

The library knows nothing about the work its handlers do. It never reads the content of a message.

## Glossary

- **Application**: the code that imports yapypl, writes the handlers, configures OpenTelemetry and calls `run()`.
- **Pipeline**: the builder that connects the stages in the order they are added and runs them.
- **Stage**: one step of a pipeline. It owns one handler, receives messages from the previous stage and sends messages to the next one.
- **Handler**: the application's synchronous code for one step. Four roles: feeder, processor, splitter, collector.
- **Message**: an application-defined object that travels between stages.
- **Stream**: the connection between two neighbouring stages, with a sending end (producer) and a receiving end (consumer).
- **Run**: one execution of `Pipeline.run()`, from the first feeder call to the collector's result or to the failure.
- **Handler call**: one invocation of a handler method: one step of the feeder's iterator, one `handle()` of a processor, splitter or collector, or the collector's `finish()`.
- **Outer span**: the short span the feeder stage opens for one feeder step and ends as soon as the step's message carries its context; the root of that message's trace and the parent of every call span on its path.
- **Call span**: the span that covers one handler call.

## Requirements

### Requirement 1: Build a pipeline

**User story:** As an application developer, I want to assemble a pipeline from handlers with a small builder, so that wiring mistakes are reported before any handler runs.

**Acceptance criteria**

1. THE library SHALL provide a `Pipeline` class whose constructor takes a non-empty pipeline name.
2. THE `Pipeline` SHALL provide the builder methods `add_feeder(handler)`, `add_processor(handler)`, `add_splitter(handler)` and `add_collector(handler)`, each returning the same `Pipeline` so that calls can be chained.
3. WHEN `add_feeder` is called on a pipeline that already has a stage THE `Pipeline` SHALL raise `PipelineBuildError`.
4. WHEN `add_processor`, `add_splitter` or `add_collector` is called on a pipeline that has no feeder THE `Pipeline` SHALL raise `PipelineBuildError`.
5. WHEN any `add_*` method is called on a pipeline that already has a collector THE `Pipeline` SHALL raise `PipelineBuildError`.
6. WHEN a handler is added whose name or description is empty, or whose name equals the name of a handler already in the pipeline, THE `Pipeline` SHALL raise `PipelineBuildError` naming the handler.
7. WHEN the pipeline name passed to the constructor is empty THE `Pipeline` SHALL raise `PipelineBuildError`.
8. WHEN `run()` is called on a pipeline that has no feeder or no collector THE `Pipeline` SHALL raise `PipelineBuildError` before any handler is called.
9. WHEN `run()` or any `add_*` method is called on a pipeline whose `run()` has already started THE `Pipeline` SHALL raise `PipelineBuildError`, because a pipeline runs once.
10. THE `Pipeline` SHALL accept a pipeline with zero processors and zero splitters, in which the feeder sends straight to the collector.

### Requirement 2: Write handlers

**User story:** As an application developer, I want four small handler interfaces with clear contracts, so that each step of my work is one short synchronous class.

**Acceptance criteria**

1. THE library SHALL provide four handler base classes: `FeederHandler`, `ProcessorHandler`, `SplitterHandler` and `CollectorHandler`.
2. EVERY handler SHALL have three fields: `role`, `name` and `description`, all strings.
3. THE handler base class SHALL set `role` itself, to `feeder`, `processor`, `splitter` or `collector` according to the base class; the application SHALL NOT give it.
4. THE application SHALL give the `name` and a short `description` when it creates a handler; a handler SHALL NOT be created without them.
5. THE `FeederHandler` SHALL define `produce()`, which returns an iterator of messages; the feeder's messages are the items of that iterator, taken one at a time.
6. THE `ProcessorHandler` SHALL define `handle(message)`, which returns exactly one message.
7. THE `SplitterHandler` SHALL define `handle(message)`, which returns a sequence of zero or more messages; zero messages drops the input message.
8. THE `CollectorHandler` SHALL define `handle(message)`, which returns nothing, and `finish()`, which returns the result of the run.
9. THE library SHALL provide a `Message` base class for application messages and SHALL NOT read any attribute of a message.
10. THE library SHALL call every handler method as synchronous code; handlers SHALL NOT need to be `async`.

### Requirement 3: Run a pipeline

**User story:** As an application developer, I want `run()` to move every message through the stages concurrently and return the collector's result, so that a pipeline behaves like one awaitable call.

**Acceptance criteria**

1. THE `Pipeline` SHALL provide `run()` as an `async` method that runs under AnyIO on the asyncio backend.
2. WHEN `run()` is awaited THE `Pipeline` SHALL connect each pair of neighbouring stages with a stream that has no buffer, and start all stages concurrently.
3. THE library SHALL call each handler method in a worker thread, so that handler code never blocks the event loop.
4. THE library SHALL make at most one handler call at a time in each stage, so that a handler needs no locking for its own state.
5. WHEN a stage sends a message and the next stage is still busy THE sending stage SHALL wait until the next stage takes the message (backpressure).
6. THE library SHALL deliver messages to every stage in the order the previous stage sent them; a splitter's parts SHALL be sent in the order of the returned sequence.
7. WHEN the feeder's iterator is exhausted THE feeder stage SHALL close its stream, and each later stage SHALL close its own outgoing stream after it has handled the last message it received.
8. WHEN the collector's incoming stream is closed THE collector stage SHALL call `finish()` once, and `run()` SHALL return the value `finish()` returned.
9. WHEN the feeder's iterator yields no messages THE `Pipeline` SHALL still call `finish()` and return its result.

### Requirement 4: Failures and cancellation

**User story:** As an application developer, I want a failed run to stop quickly and tell me which handler failed, so that I can find the cause without unwrapping exception groups.

**Acceptance criteria**

1. WHEN a handler call raises an exception THE `Pipeline` SHALL stop the run: no new handler call starts in any stage, and the collector's `finish()` is not called unless it is the call that failed.
2. WHEN a handler call raises an exception THE `run()` SHALL raise one `PipelineRunError`, not an exception group, whose message names the pipeline, the stage (its position and its handler's role), the handler and the handler method in readable text, and whose `__cause__` is the original exception.
3. WHEN a run stops because of a failure THE library SHALL wait for handler calls already running in worker threads to return before `run()` raises.
4. WHEN two handler calls fail in the same run THE `PipelineRunError` SHALL describe the first failure and the library SHALL record every failure on its own call span.
5. WHEN the task awaiting `run()` is cancelled THE `Pipeline` SHALL stop the run as in criterion 1, wait for running handler calls to return, and let the cancellation propagate unchanged.
6. THE library SHALL define `PipelineBuildError` and `PipelineRunError` without a common base class of its own; each SHALL derive directly from `Exception`.

### Requirement 5: One trace per feeder message

**User story:** As an operator, I want one trace for each message the feeder produces, so that each input (for example one question in a chat) is its own trace that I can find and read, however long the pipeline runs.

**Acceptance criteria**

1. THE library SHALL NOT open a span that covers a whole run, because in a long-running pipeline, such as a chat, it would stay open as long as the application runs.
2. EACH outer span (Requirement 6.1) SHALL be the root of its own trace, even when `run()` is awaited while an application span is current.
3. THE call span of the collector's `finish()`, which handles no message and has no outer span, SHALL be the root of its own trace.

### Requirement 6: Outer spans and call spans

**User story:** As an operator, I want one outer span for each message the feeder produces, with the call span of every handler call on that message's path under it, so that I can see the whole processing of one input (for example one question in a chat) from the feeder to the collector, and where its time went.

**Acceptance criteria**

1. WHEN the feeder stage is about to take the next message from the feeder's iterator THE feeder stage SHALL open an outer span named `message <pipeline name>`, of kind `INTERNAL`, as the root of a new trace (Requirement 5.2); the outer span is the parent of every call span on the path of the message that step produces.
2. THE outer span SHALL carry the attributes `yapypl.pipeline.name` and `yapypl.message.index` (0-based position of the message in the feeder's output).
3. THE library SHALL carry the context of the outer span with each message through the streams in the W3C Trace Context format (`traceparent`, and `tracestate` when present), next to the application's message and not inside it; handlers SHALL receive only the application's message. THE library SHALL encode and decode this context itself, without using or changing the application's global propagator.
4. WHEN a splitter returns the parts of a message THE library SHALL send every part with the same outer span context as that message; a split SHALL NOT open or end any outer span.
5. THE library SHALL start one call span per handler call, of kind `INTERNAL`, named `<handler role> <handler name>` (for example `splitter chunking`). The call span of a feeder step SHALL be a child of the outer span the feeder stage opened for that step; the call span of a processor, splitter or collector `handle()` SHALL be a child of the outer span whose context came with the message; the call span of the collector's `finish()` SHALL be the root of its own trace (Requirement 5.3). Each call span SHALL take its parent from the message it handles, never from message order or from the stage, so that the call spans of one feeder message are siblings under its outer span even when messages of different outer spans interleave.
6. THE call span SHALL carry the attributes `yapypl.pipeline.name`, `yapypl.handler.role`, `yapypl.handler.name` and `yapypl.handler.description` (the three fields of its handler, Requirement 2.2), `yapypl.stage.index` (0-based stage position), `yapypl.handler.method` (`produce`, `handle` or `finish`), `yapypl.call.index` (0-based count of calls of that method in that stage during the run) and, on every call span except that of the collector's `finish()`, `yapypl.message.index` (the index of the outer span the call belongs to, Requirement 6.2).
7. THE call span of a splitter SHALL also carry `yapypl.splitter.parts`, the number of messages the call returned.
8. WHEN a feeder step finds the iterator exhausted THE feeder stage SHALL set `yapypl.feeder.exhausted` to `true` on that step's call span and outer span, and SHALL end the outer span with status `UNSET` right after the call span.
9. THE call span SHALL start just before the handler method is called and end as soon as it returns or raises, so that its duration excludes time spent waiting to receive or send a message.
10. WHILE a handler method runs THE call span SHALL be the current OpenTelemetry span in the handler's thread, so that spans the handler or an instrumented library starts (for example an HTTP client) become its children, and the handler can add its own attributes and events to it.
11. WHEN a feeder step returns a message THE feeder stage SHALL attach the outer span's context to the message and then end the outer span at once, with status `UNSET`, before it sends the message, so that the outer span is short; no other stage SHALL end an outer span. Later call spans SHALL become children of the outer span through the context that travels with the message, although the outer span has already ended.
12. WHEN a handler call raises an exception THE library SHALL record the exception on its call span as an exception event and end the call span with status `ERROR`.
13. IF a feeder step raises an exception, or the run is cancelled while a feeder step runs, THEN THE feeder stage SHALL end that step's outer span with status `ERROR` and a description that names the failed handler, or says that the run was cancelled.

### Requirement 7: Tracing configuration and privacy

**User story:** As an application developer, I want tracing to follow the OpenTelemetry setup of my application and to stay silent when there is none, so that the library never forces a backend on me or leaks my data.

**Acceptance criteria**

1. THE library SHALL create spans only through the OpenTelemetry API, with a tracer named `yapypl` and the installed yapypl version as instrumentation version.
2. THE `Pipeline` constructor SHALL accept an optional `tracer_provider`; WHEN none is given THE library SHALL use the global tracer provider at the time `run()` starts.
3. WHEN no OpenTelemetry SDK is configured THE `Pipeline` SHALL behave exactly as with an SDK, and its spans SHALL be the API's no-op spans.
4. THE library SHALL NOT record message contents, message representations, handler return values or the collector's result in any span, event or attribute.
5. THE library SHALL record a failed call's exception type, message and stack trace in the call span's exception event; THE documentation of `PipelineRunError` and of tracing SHALL state that exception messages written by handlers reach the trace.
6. THE library SHALL NOT configure a tracer provider, an exporter or a propagator, and SHALL NOT send data anywhere by itself.

### Requirement 8: Package and dependencies

**User story:** As an application developer, I want a small, typed package with few dependencies, so that adding yapypl does not pull a tracing backend into my application.

**Acceptance criteria**

1. THE `pyproject.toml` SHALL keep `requires-python = ">=3.14"`, so that installing on a newer Python is not blocked.
2. THE `pyproject.toml` SHALL declare the classifier `Programming Language :: Python :: 3.14` as the tested version.
3. THE `README.md` SHALL state: "Tested on CPython 3.14; newer versions should work but are not tested".
4. THE package SHALL have exactly two runtime dependencies: `anyio` (MIT) and `opentelemetry-api` (Apache-2.0).
5. THE OpenTelemetry SDK SHALL appear only in the development dependency group, for tests and examples.
6. THE package SHALL publish exactly these names from the top-level `yapypl` module: `Pipeline`, `Message`, `FeederHandler`, `ProcessorHandler`, `SplitterHandler`, `CollectorHandler`, the error classes of Requirements 1 and 4, and the span formatter `format_span` (Requirement 14).
7. THE package SHALL keep stages, producers, consumers and the tracing machinery private: none of them is published, and an application uses yapypl only by subclassing the four handler base classes and `Message`, by building and running a `Pipeline`, and optionally by plugging `format_span` into its exporter.
8. THE package SHALL ship type hints on every public name and keep the `py.typed` marker.

### Requirement 9: Tests

**User story:** As a maintainer, I want tests that check both the pipeline behaviour and the spans it emits, so that a change that breaks tracing fails the build.

**Acceptance criteria**

1. THE tests SHALL run with `uv run pytest` and their folders SHALL mirror `src/yapypl/`.
2. THE tests SHALL check spans with the OpenTelemetry SDK's in-memory span exporter and a tracer provider passed to the `Pipeline`, without changing the global tracer provider.
3. THE tests SHALL cover every acceptance criterion of Requirements 1 to 7 and 14, including a handler failure in each handler role, a cancelled run and a run with no tracer provider configured.
4. THE tests SHALL use only stub handlers defined in the tests and SHALL NOT access the network.

### Requirement 10: Automated checks

**User story:** As a maintainer, I want formatting, lint, types, module boundaries and tests checked automatically, so that a change that breaks the agreed style, types, boundaries or behaviour is caught before it is accepted.

**Acceptance criteria**

1. THE repository SHALL check formatting and lint of the production package, `tests/` and `examples/` with Ruff.
2. THE repository SHALL type-check the production package, `tests/` and `examples/` with Pyright, with `reportPrivateUsage = error` for production code and `examples/`, and with `reportPrivateUsage` and `reportPrivateImportUsage` off and every other check on inside `tests/`.
3. THE repository SHALL check module boundaries with import-linter contracts that declare the modules of the approved design, their layer order, the independent siblings and the forbidden dependencies, with `exclude_type_checking_imports = false`.
4. THE import-linter contracts SHALL analyse the production package and `tests/` and SHALL permit `tests/` to reach any module's internals; each contract's name SHALL state the rule, why the dependency is not allowed and the allowed direction.
5. THE repository SHALL run the tests with pytest (Requirement 9).
6. THE configuration of Ruff, Pyright, import-linter and pytest SHALL live in `pyproject.toml`, with no separate configuration files.
7. THE repository-root `tests/` package SHALL be the only test-code scope, including fixtures, `conftest.py` and helpers.
8. EACH check SHALL state its coverage: the files it analyses and the kinds of violation it can and cannot see.
9. IF a check did not run, or cannot determine a boundary, THEN it SHALL count as not passed; no rule SHALL be weakened and no finding suppressed to make a check pass.

### Requirement 11: Development entry points

**User story:** As a person, an agent or an automation job working on yapypl, I want one documented set of commands for setup, tests and every check, so that everyone sets up and verifies the project the same way, on the same pinned versions.

**Acceptance criteria**

1. THE `README.md` SHALL document one set of commands: one that sets up the development environment, one that runs the tests, and one for each check of Requirement 10.
2. THE documented commands SHALL be the entry points for these operations for people, agents and automation alike; a tool's native command MAY serve as an entry point.
3. THE development dependency group in `pyproject.toml` SHALL declare every tool the documented commands use, and `uv.lock` SHALL pin their versions together with the runtime dependencies.
4. THE documented commands SHALL run on the versions pinned in `uv.lock` and SHALL NOT change `uv.lock`; IF `uv.lock` does not match `pyproject.toml` THEN the commands SHALL fail instead of updating it.
5. THE documented commands SHALL use the Python version the repository declares in `.python-version`.
6. THE documented setup, test and check commands SHALL NOT update dependencies; updating dependencies SHALL be a separate, deliberate change.
7. WHERE a documented command needs something that differs between platforms THE `README.md` SHALL state the difference next to the command.

### Requirement 12: Examples

**User story:** As a new user, I want a short series of runnable examples, from a minimal pipeline to pipelines that read and write files, so that I can learn yapypl step by step and copy the closest one as the composition root of my application.

**Acceptance criteria**

1. THE repository SHALL contain three examples in `examples/`, each one application script, in this learning order:
   1. **Hello world:** a feeder yields three greeting messages from a list in the code, one processor turns each greeting into upper case, and a collector returns the greetings as a list.
   2. **Word count:** a feeder reads a text file line by line, a splitter splits each line into words, a processor turns each word into lower case without punctuation, and a collector counts the words; the example prints the five most frequent words with their counts.
   3. **JSON Lines to CSV:** a feeder reads a JSON Lines file of orders with the fields `id`, `item`, `quantity` and `unit_price`, a processor turns each order into one CSV row with its total (`quantity` × `unit_price`), and a collector writes the rows to a CSV file in a new temporary directory and returns the file's path; the processor adds the attribute `example.order.id` to its call span through the OpenTelemetry API (Requirement 6.10).
2. EACH example SHALL be user code that uses only the public API of yapypl (Requirement 8.6).
3. EACH example SHALL configure the OpenTelemetry SDK with `ConsoleSpanExporter(formatter=format_span)` (Requirement 14), so that its run prints one readable line per finished span instead of the SDK's default JSON.
4. WHEN an example is run from the repository root THE example SHALL print its result and the spans of the run to the terminal and exit with code 0.
5. THE input files the examples read SHALL be in the repository under `examples/`; the examples SHALL need no external service, network access or credentials.
6. THE `README.md` SHALL list the examples in learning order, with one line on what each adds to the previous one.

### Requirement 13: No magic strings; standard message formats

**User story:** As a maintainer, I want every string that carries meaning to be defined once, under a name, by its owner, and every message the code produces to be built through standard formats defined in one place, so that changing a string or a format is one edit, no copy can drift, and all messages look alike.

**Acceptance criteria**

1. THE code of the production package and `tests/` SHALL define each string that carries meaning once, under a name, in the module that owns its meaning, as a constant, an enum, a formatting function or a template. Strings that carry meaning include span names, attribute keys and values, and templates.
2. THE code SHALL use such a string only through its name; the same literal SHALL NOT be written twice.
3. WHEN a string is built from parts, such as the span name `<handler role> <handler name>`, THE owner SHALL provide one formatting function or template that builds it, and every place that needs the string SHALL call it.
4. THE library SHALL standardize every message it produces at two levels, both defined in one place: a common format that all messages share, and a specific format for each kind of message (error messages, warnings, info and log lines, printed output), each built on the common format. All four specific formats SHALL exist in this version, including those of kinds the code does not produce yet.
5. THE library SHALL build every message it produces through the specific format of its kind and SHALL NOT write free-form message text inline, such as `"Error: cannot read file ..."`.
6. THE error messages SHALL include the messages of `PipelineBuildError` and `PipelineRunError` and the status descriptions of the outer spans (Requirement 6.13).
7. THE tests SHALL use the owners' names and formats where they can, and SHALL check every named string and format of the production package. WHERE a test has no other way to check one, such as the written-out value of a constant or the text a format function builds, it MAY write the literal.
8. THE rule SHALL NOT apply to docstrings, comments, and the input data of tests and examples. THE message formats of criteria 4 to 6 SHALL apply only to the library's own messages: examples are user code and MAY print messages of their own.
9. THE review of every change SHALL check this rule, because no automated check of Requirement 10 covers it.

### Requirement 14: Readable span lines

**User story:** As an application developer, I want a ready formatter that prints each finished span as one readable line, so that I can follow a run in the terminal without reading JSON.

**Acceptance criteria**

1. THE library SHALL provide a public function `format_span` that takes a finished span and returns one readable line ending with a line separator, so that an application can pass it to the SDK as `ConsoleSpanExporter(formatter=format_span)`.
2. WHEN the span is a call span THE line SHALL show the handler's role, the handler's name, the stage position, the message index and the span's duration in milliseconds; the line of the collector's `finish()` call span, which has no message, SHALL leave out the message index.
3. WHEN the span is an outer span THE line SHALL show the pipeline name, the message index and the span's duration in milliseconds.
4. WHEN the span was not started by yapypl THE line SHALL show the span's name and its duration in milliseconds.
5. WHEN the span's status is `ERROR` THE line SHALL also show that status, whatever kind of span it is; a span with any other status SHALL show no status.
6. THE library SHALL build the line with its format for info and log lines (Requirement 13.4).
7. THE formatter SHALL read only the span's name, its start and end times, its status and the yapypl attributes of Requirement 6, and SHALL show no other attribute, so that no application data reaches the line (Requirement 7.4).
8. THE formatter SHALL NOT make the OpenTelemetry SDK a runtime dependency of yapypl (Requirements 8.4 and 8.5); an application that uses it already has the SDK installed.
9. THE library SHALL still configure no exporter itself (Requirement 7.6); plugging the formatter in is the application's choice.

## Non-functional requirements

1. **Responsiveness:** handler code SHALL never run on the event loop thread (Requirement 3.3).
2. **Memory:** with unbuffered streams and one call at a time per stage, a run SHALL hold at most one message in each stage plus one message waiting in each send, apart from the parts of a splitter's returned sequence and the collector's own state.
3. **Overhead without an SDK:** the library SHALL add no work beyond the OpenTelemetry API's no-op calls when no SDK is configured (Requirement 7.3).
4. **Privacy:** no message content leaves the application through the library (Requirement 7.4).

## Out of scope for this version

- Extension points other than handlers, such as middleware; a later version publishes one as a new contract.
- Structured fields on `PipelineRunError`; a later version adds them when a real need appears.
- A span that covers a whole run (Requirement 5.1).
- Workers inside a stage: a stage always makes one handler call at a time (Requirement 3.4). If parallelism is needed later, it comes from fanning out to several stages, each with one handler, not from workers inside a stage.
- Buffered streams.
- OpenTelemetry metrics and logs; spans are the only signal.
- Retry, timeouts per handler call, dead-letter handling and skip-on-error policies.
- Fan-in, fan-out and branching graphs; the pipeline is linear.
- `async` handlers.
- Runtime checks that neighbouring stages exchange compatible message types.
- Diagrams or text descriptions of a pipeline generated from code.
- The trio backend.
- Releasing and publishing the package.
