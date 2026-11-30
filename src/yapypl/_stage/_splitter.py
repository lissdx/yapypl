"""The splitter stage: a middle stage of a pipeline; sends the parts of one message in order."""

from functools import partial
from typing import TYPE_CHECKING, Any

from .._handler import HandlerMethod, SplitterHandler
from .._tracing import mark_splitter_parts, parent_context
from ._stage import Stage

if TYPE_CHECKING:
    from opentelemetry.trace import Tracer

    from .._handler import Message
    from ._consumer import Consumer
    from ._control import RunControl
    from ._producer import Producer


class SplitterStage(Stage[SplitterHandler[Any, Any]]):
    """The stage of a splitter: sends zero or more parts for each received message."""

    def __init__(
        self,
        handler: SplitterHandler[Any, Any],
        *,
        index: int,
        pipeline_name: str,
        tracer: Tracer,
        control: RunControl,
        consumer: Consumer,
        producer: Producer,
    ) -> None:
        """Keep the splitter and both stream ends: a splitter stage receives and sends."""
        super().__init__(
            handler,
            index=index,
            pipeline_name=pipeline_name,
            tracer=tracer,
            control=control,
            consumer=consumer,
            producer=producer,
        )
        self._consumer = consumer
        self._producer = producer

    def _parts(self, message: Message) -> tuple[Message, ...]:
        """Call the handler and materialize its parts together inside the worker call span."""
        return tuple(self._handler.handle(message))

    async def _loop(self) -> None:
        """Split each received message and send its parts with the same carrier and index."""
        async for envelope in self._consumer:
            parts = await self._call(
                HandlerMethod.HANDLE,
                partial(self._parts, envelope.message),
                parent_context(envelope.carrier),
                envelope.message_index,
                annotate=mark_splitter_parts,
            )
            for part in parts:
                await self._producer.send(envelope.with_message(part))
