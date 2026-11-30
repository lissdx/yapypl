# yapypl

Yet another Python pipeline: a small in-process pipeline library. A feeder, processors, splitters and a collector run concurrently and pass messages through streams; every handler call is traced with OpenTelemetry.

Status: the spec is approved, and the library is being built task by task from [`.kiro/specs/build-a-pipeline-library-with/tasks.md`](.kiro/specs/build-a-pipeline-library-with/tasks.md). Until a module's task is done, the module holds only its purpose.

Where everything lives: [`docs/PROJECT_MAP.md`](docs/PROJECT_MAP.md).
