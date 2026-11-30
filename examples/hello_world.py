"""Turn three greetings into upper case and print the result with readable traces."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import anyio
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from yapypl import CollectorHandler, FeederHandler, Message, Pipeline, ProcessorHandler, format_span

if TYPE_CHECKING:
    from collections.abc import Iterator


@dataclass(frozen=True)
class Greeting(Message):
    text: str


class GreetingFeeder(FeederHandler[Greeting]):
    def produce(self) -> Iterator[Greeting]:
        greetings = ["Hello, world!", "Welcome to yapypl!", "Happy pipelining!"]
        for text in greetings:
            yield Greeting(text)


class UpperProcessor(ProcessorHandler[Greeting, Greeting]):
    def handle(self, message: Greeting) -> Greeting:
        return Greeting(message.text.upper())


class GreetingCollector(CollectorHandler[Greeting, list[str]]):
    def __init__(self) -> None:
        super().__init__(name="greetings-out", description="Collect the uppercase greetings")
        self._greetings: list[str] = []

    def handle(self, message: Greeting) -> None:
        self._greetings.append(message.text)

    def finish(self) -> list[str]:
        return self._greetings


def main() -> None:
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter(formatter=format_span)))
    trace.set_tracer_provider(provider)

    pipeline = (
        Pipeline("hello-world")
        .add_feeder(GreetingFeeder(name="greetings-in", description="Yield three greetings"))
        .add_processor(
            UpperProcessor(name="upper", description="Turn each greeting into upper case")
        )
        .add_collector(GreetingCollector())
    )
    try:
        print(anyio.run(pipeline.run))
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()
