"""Span names, the SpanAttribute keys, and the tracer name and version."""

from enum import StrEnum
from importlib.metadata import version
from typing import TYPE_CHECKING

from .._core import LIBRARY_NAME

if TYPE_CHECKING:
    from opentelemetry.trace import Tracer, TracerProvider


def outer_span_name(pipeline_name: str) -> str:
    """Return the name of an outer span: ``message <pipeline name>``."""
    return f"message {pipeline_name}"


def call_span_name(role: str, handler_name: str) -> str:
    """Return the name of a call span: ``<handler role> <handler name>``."""
    return f"{role} {handler_name}"


class SpanAttribute(StrEnum):
    """The keys of the span attributes that the library writes; each starts with its name."""

    PIPELINE_NAME = f"{LIBRARY_NAME}.pipeline.name"
    MESSAGE_INDEX = f"{LIBRARY_NAME}.message.index"
    HANDLER_ROLE = f"{LIBRARY_NAME}.handler.role"
    HANDLER_NAME = f"{LIBRARY_NAME}.handler.name"
    HANDLER_DESCRIPTION = f"{LIBRARY_NAME}.handler.description"
    HANDLER_METHOD = f"{LIBRARY_NAME}.handler.method"
    STAGE_INDEX = f"{LIBRARY_NAME}.stage.index"
    CALL_INDEX = f"{LIBRARY_NAME}.call.index"
    SPLITTER_PARTS = f"{LIBRARY_NAME}.splitter.parts"
    FEEDER_EXHAUSTED = f"{LIBRARY_NAME}.feeder.exhausted"


def tracer_for(provider: TracerProvider) -> Tracer:
    """Return the library's tracer from a provider: named after the library, at its version.

    The version is the installed version of the library, read on each call.
    """
    return provider.get_tracer(LIBRARY_NAME, version(LIBRARY_NAME))
