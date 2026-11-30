"""The processor stage: a middle stage of a pipeline; turns each message into one message."""

from functools import partial
from typing import TYPE_CHECKING, Any

from .._handler import HandlerMethod, ProcessorHandler
from .._tracing import parent_context
from ._stage import Stage

if TYPE_CHECKING:
    from opentelemetry.trace import Tracer

    from ._consumer import Consumer
    from ._control import RunControl
    from ._producer import Producer


class ProcessorStage(Stage[ProcessorHandler[Any, Any]]):
    """The stage of a processor: sends on one message for each message it receives."""

    def __init__(
        self,
        handler: ProcessorHandler[Any, Any],
        *,
        index: int,
        pipeline_name: str,
        tracer: Tracer,
        control: RunControl,
        consumer: Consumer,
        producer: Producer,
    ) -> None:
        """Keep the processor and both stream ends: a processor stage receives and sends."""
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

    async def _loop(self) -> None:
        """Handle each received message and send the result on with its carrier and index.

        The parent of each call span is the outer span of the message's carrier.
        """
        async for envelope in self._consumer:
            result = await self._call(
                HandlerMethod.HANDLE,
                partial(self._handler.handle, envelope.message),
                parent_context(envelope.carrier),
                envelope.message_index,
            )
            await self._producer.send(envelope.with_message(result))
