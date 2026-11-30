"""Count normalized words from the bundled text and print the top five with traces."""

import string
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import anyio
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from yapypl import (
    CollectorHandler,
    FeederHandler,
    Message,
    Pipeline,
    ProcessorHandler,
    SplitterHandler,
    format_span,
)

if TYPE_CHECKING:
    from collections.abc import Iterator


@dataclass(frozen=True)
class Line(Message):
    text: str


@dataclass(frozen=True)
class Word(Message):
    text: str


class LineFeeder(FeederHandler[Line]):
    def __init__(self, path: Path) -> None:
        super().__init__(name="lines", description="Read the input text one line at a time")
        self._path = path

    def produce(self) -> Iterator[Line]:
        with self._path.open(encoding="utf-8") as source:
            for line in source:
                yield Line(line)


class WordSplitter(SplitterHandler[Line, Word]):
    def handle(self, message: Line) -> list[Word]:
        return [Word(word) for word in message.text.split()]


class WordNormalizer(ProcessorHandler[Word, Word]):
    def handle(self, message: Word) -> Word:
        return Word(message.text.strip(string.punctuation).lower())


class WordCounter(CollectorHandler[Word, Counter[str]]):
    def __init__(self) -> None:
        super().__init__(name="count", description="Count nonempty normalized words")
        self._counts: Counter[str] = Counter()

    def handle(self, message: Word) -> None:
        if message.text:
            self._counts[message.text] += 1

    def finish(self) -> Counter[str]:
        return self._counts


def main() -> None:
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter(formatter=format_span)))
    trace.set_tracer_provider(provider)

    pipeline = (
        Pipeline("word-count")
        .add_feeder(LineFeeder(Path(__file__).parent / "data" / "words.txt"))
        .add_splitter(WordSplitter(name="split", description="Split each line on whitespace"))
        .add_processor(
            WordNormalizer(name="normalize", description="Strip boundary punctuation and lowercase")
        )
        .add_collector(WordCounter())
    )
    try:
        counts = anyio.run(pipeline.run)
        for word, count in counts.most_common(5):
            print(f"{word}: {count}")
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()
