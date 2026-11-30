"""The errors of a pipeline: PipelineBuildError and PipelineRunError."""


class PipelineBuildError(Exception):
    """A broken build rule of a pipeline.

    The pipeline raises it from its constructor, from an ``add_*`` method or from ``run()``,
    before it calls any handler. The message states the broken rule, with the name of the
    pipeline when it has one and, for some rules, the role of the rejected handler, its name
    or both.
    """


class PipelineRunError(Exception):
    """A failed run of a pipeline: a handler call raised an exception.

    ``run()`` raises one such error for a failed run, never an exception group. The message
    names the pipeline, the stage with its position and its handler's role, the handler and the
    handler method. It does not repeat the message of the handler's exception: that exception is
    the ``__cause__`` of the error. When several handler calls fail in one run, the error
    describes the first failure.

    Exception messages written by handlers reach the trace. The call span of a failed call
    records the type, the message and the stack trace of its exception, so a handler must not
    put into an exception message what must not leave the application.
    """
