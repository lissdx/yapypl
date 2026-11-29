# yapypl

Yet another Python pipeline: a small in-process pipeline library. A feeder, processors and a collector run concurrently and pass messages through streams; every handler call is traced with OpenTelemetry.

Status: skeleton. The modules hold only their purpose; the code comes with the spec.

## Layout

- [`src/yapypl/pipeline.py`](src/yapypl/pipeline.py): the pipeline builder and its run.
- [`src/yapypl/stage/`](src/yapypl/stage/): the stages and what they work with: messages, handlers, producers and consumers.
