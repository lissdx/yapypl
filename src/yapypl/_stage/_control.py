"""Run control and stage failures: RunControl, StageFailure, failure and cancel descriptions."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .._core import error_message, quoted

if TYPE_CHECKING:
    from anyio import CancelScope

    from .._handler import HandlerMethod

# The text of an error message that names a failed handler call. ``{p}`` is the quoted pipeline
# name and ``{h}`` the quoted handler name.
FAILURE_TEMPLATE = "pipeline {p}: {role} {h} (stage {index}) failed in {method}"

# The text of an error message for a run that was cancelled without a failure. ``{p}`` is the
# quoted pipeline name.
CANCELLED_TEMPLATE = "pipeline {p}: run cancelled"


@dataclass(frozen=True, slots=True)
class StageFailure:
    """A failed handler call: where it failed, and the exception that the handler raised."""

    pipeline_name: str
    stage_index: int
    role: str
    handler_name: str
    method: HandlerMethod
    cause: Exception

    @property
    def description(self) -> str:
        """The error message that names the failed handler call.

        It names the pipeline, the stage, the handler and the handler method. It does not repeat
        the message of the cause.
        """
        return error_message(
            FAILURE_TEMPLATE.format(
                p=quoted(self.pipeline_name),
                role=self.role,
                h=quoted(self.handler_name),
                index=self.stage_index,
                method=self.method.value,
            )
        )


class RunControl:
    """The state that the stages of one run share: the first failure, and the scope to cancel.

    All stages run on the event loop thread, so the run control needs no lock.
    """

    def __init__(self, pipeline_name: str) -> None:
        """Start a run of the named pipeline without a failure and without a scope."""
        self._pipeline_name = pipeline_name
        self._scope: CancelScope | None = None
        self._failure: StageFailure | None = None

    def bind(self, scope: CancelScope) -> None:
        """Set the cancel scope that the first failure cancels: the scope the stages run in.

        The scope is bound once, before a stage starts. A failure kept earlier does not cancel
        a scope bound later.
        """
        self._scope = scope

    def fail(self, failure: StageFailure) -> None:
        """Keep the first failure and cancel the bound scope; a later failure changes nothing.

        Without a bound scope the failure is kept and nothing is cancelled.
        """
        if self._failure is not None:
            return
        self._failure = failure
        if self._scope is not None:
            self._scope.cancel()

    @property
    def failure(self) -> StageFailure | None:
        """The first failure of the run, or ``None`` when no handler call has failed."""
        return self._failure

    def stop_description(self) -> str:
        """Return why the run stopped: the failure's description, or that the run was cancelled."""
        if self._failure is not None:
            return self._failure.description
        return error_message(CANCELLED_TEMPLATE.format(p=quoted(self._pipeline_name)))
