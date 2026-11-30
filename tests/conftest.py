"""The shared fixtures of the tests: the AnyIO backend and the in-memory span exporter."""

from typing import TYPE_CHECKING

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

if TYPE_CHECKING:
    from collections.abc import Iterator

# What the span_exporter fixture gives: an SDK tracer provider and its in-memory exporter.
type ProviderAndExporter = tuple[TracerProvider, InMemorySpanExporter]

# The AnyIO backend that the tests run on: the library runs on asyncio only.
ANYIO_BACKEND = "asyncio"


@pytest.fixture
def anyio_backend() -> str:
    """Run the AnyIO tests on asyncio."""
    return ANYIO_BACKEND


@pytest.fixture
def span_exporter() -> Iterator[ProviderAndExporter]:
    """Yield an SDK tracer provider and the in-memory exporter that gets its finished spans.

    The provider exports every span as soon as it ends. It is never set as the global tracer
    provider, registers no exit handler, and is shut down after the test.
    """
    exporter = InMemorySpanExporter()
    provider = TracerProvider(shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    yield provider, exporter
    provider.shutdown()
