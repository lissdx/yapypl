"""Convert bundled orders to a retained temporary CSV, with totals and readable traces."""

import csv
import json
import tempfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

import anyio
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from yapypl import CollectorHandler, FeederHandler, Message, Pipeline, ProcessorHandler, format_span

if TYPE_CHECKING:
    from collections.abc import Iterator

_ORDER_ID_ATTRIBUTE = "example.order.id"


@dataclass(frozen=True)
class Order(Message):
    id: str
    item: str
    quantity: int
    unit_price: Decimal


@dataclass(frozen=True)
class CsvRow(Message):
    id: str
    item: str
    quantity: int
    unit_price: Decimal
    total: Decimal


class OrderFeeder(FeederHandler[Order]):
    def __init__(self, path: Path) -> None:
        super().__init__(name="orders", description="Read orders from the JSON Lines input")
        self._path = path

    def produce(self) -> Iterator[Order]:
        with self._path.open(encoding="utf-8") as source:
            for line in source:
                yield Order(**json.loads(line, parse_float=Decimal))


class TotalProcessor(ProcessorHandler[Order, CsvRow]):
    def handle(self, message: Order) -> CsvRow:
        trace.get_current_span().set_attribute(_ORDER_ID_ATTRIBUTE, message.id)
        return CsvRow(
            id=message.id,
            item=message.item,
            quantity=message.quantity,
            unit_price=message.unit_price,
            total=message.quantity * message.unit_price,
        )


class CsvCollector(CollectorHandler[CsvRow, Path]):
    def __init__(self) -> None:
        super().__init__(name="csv", description="Write the collected rows to a temporary CSV")
        self._rows: list[CsvRow] = []

    def handle(self, message: CsvRow) -> None:
        self._rows.append(message)

    def finish(self) -> Path:
        path = Path(tempfile.mkdtemp(prefix="yapypl-example-")) / "orders.csv"
        with path.open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(("id", "item", "quantity", "unit_price", "total"))
            writer.writerows(
                (row.id, row.item, row.quantity, row.unit_price, row.total) for row in self._rows
            )
        return path


def main() -> None:
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter(formatter=format_span)))
    trace.set_tracer_provider(provider)

    pipeline = (
        Pipeline("jsonl-to-csv")
        .add_feeder(OrderFeeder(Path(__file__).parent / "data" / "orders.jsonl"))
        .add_processor(TotalProcessor(name="total", description="Calculate each order total"))
        .add_collector(CsvCollector())
    )
    try:
        print(anyio.run(pipeline.run))
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()
