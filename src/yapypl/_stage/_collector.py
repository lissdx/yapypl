"""The collector stage: the last stage of a pipeline; takes every message and keeps the result."""

from functools import partial
from typing import TYPE_CHECKING, Any

from anyio.lowlevel import checkpoint_if_cancelled

from .._handler import CollectorHandler, HandlerMethod
from .._tracing import parent_context, root_context
from ._stage import Stage

if TYPE_CHECKING:
    from opentelemetry.trace import Tracer

    from ._consumer import Consumer
    from ._control import RunControl


class CollectorStage[ResultT](Stage[CollectorHandler[Any, ResultT]]):
    """Handle every input in order and retain the exact finish result after success."""

    def __init__(
        self,
        handler: CollectorHandler[Any, ResultT],
        *,
        index: int,
        pipeline_name: str,
        tracer: Tracer,
        control: RunControl,
        consumer: Consumer,
    ) -> None:
        """Keep the collector and its consumer; result is available after finish succeeds."""
        super().__init__(
            handler,
            index=index,
            pipeline_name=pipeline_name,
            tracer=tracer,
            control=control,
            consumer=consumer,
            producer=None,
        )
        self._consumer = consumer
        self.result: ResultT

    async def _loop(self) -> None:
        """Handle inputs with their own trace parents, then finish in a new trace unless stopped."""
        async for envelope in self._consumer:
            await self._call(
                HandlerMethod.HANDLE,
                partial(self._handler.handle, envelope.message),
                parent_context(envelope.carrier),
                envelope.message_index,
            )
        await checkpoint_if_cancelled()
        self.result = await self._call(
            HandlerMethod.FINISH, self._handler.finish, root_context(), None
        )
