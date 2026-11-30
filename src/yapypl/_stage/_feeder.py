"""The feeder stage: the first stage of a pipeline; sends the messages its handler produces."""

from typing import TYPE_CHECKING, Any, cast

from anyio import get_cancelled_exc_class
from anyio.lowlevel import checkpoint_if_cancelled

from .._handler import FeederHandler, HandlerMethod
from .._tracing import (
    carrier_of,
    context_of,
    end_outer_span,
    fail_outer_span,
    mark_feeder_exhausted,
    open_outer_span,
)
from ._envelope import Envelope
from ._stage import HandlerFailedError, Stage

if TYPE_CHECKING:
    from collections.abc import Iterator

    from opentelemetry.trace import Span, Tracer

    from .._handler import Message
    from ._control import RunControl
    from ._producer import Producer

# Iterator exhaustion is distinct from every application message.
END = object()


def mark_exhausted_step(span: Span, step: object) -> None:
    """Mark the call span when the iterator step found no more messages."""
    if step is END:
        mark_feeder_exhausted(span)


class FeederStage(Stage[FeederHandler[Any]]):
    """The stage of a feeder: gives each iterator step its own root outer span."""

    def __init__(
        self,
        handler: FeederHandler[Any],
        *,
        index: int,
        pipeline_name: str,
        tracer: Tracer,
        control: RunControl,
        producer: Producer,
    ) -> None:
        """Keep the feeder and its producer; obtain the iterator inside the first call."""
        super().__init__(
            handler,
            index=index,
            pipeline_name=pipeline_name,
            tracer=tracer,
            control=control,
            consumer=None,
            producer=producer,
        )
        self._producer = producer
        self._iterator: Iterator[Message] | None = None

    def _next(self) -> object:
        """Create the iterator once, then advance it, inside the worker's current call span."""
        if self._iterator is None:
            self._iterator = self._handler.produce()
        return next(self._iterator, END)

    async def _loop(self) -> None:
        """End each step's outer span before sending its message or finishing the stage."""
        index = 0
        while True:
            outer = open_outer_span(self._tracer, self._pipeline_name, index)
            try:
                step = await self._call(
                    HandlerMethod.PRODUCE,
                    self._next,
                    context_of(outer),
                    index,
                    annotate=mark_exhausted_step,
                )
                await checkpoint_if_cancelled()
            except HandlerFailedError, get_cancelled_exc_class():
                fail_outer_span(outer, self._control.stop_description())
                raise
            if step is END:
                end_outer_span(outer, exhausted=True)
                return
            envelope = Envelope(cast("Message", step), carrier_of(outer), index)
            end_outer_span(outer)
            await self._producer.send(envelope)
            index += 1
