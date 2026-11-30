"""The exact public names and object identities of the library."""

from typing import TYPE_CHECKING

import pytest

import yapypl
from yapypl import _errors, _pipeline
from yapypl._handler import _handler
from yapypl._tracing import _format

if TYPE_CHECKING:
    from collections.abc import Callable

# The nine API objects, taken from the files that define them. Their names are derived here.
PUBLISHED = (
    _pipeline.Pipeline,
    _handler.Message,
    _handler.FeederHandler,
    _handler.ProcessorHandler,
    _handler.SplitterHandler,
    _handler.CollectorHandler,
    _errors.PipelineBuildError,
    _errors.PipelineRunError,
    _format.format_span,
)


def test_the_public_names_are_exactly_the_names_of_the_nine_owned_objects() -> None:
    assert {name for name in vars(yapypl) if not name.startswith("_")} == {
        owned.__name__ for owned in PUBLISHED
    }


@pytest.mark.parametrize("owned", PUBLISHED, ids=[owned.__name__ for owned in PUBLISHED])
def test_each_published_name_is_the_object_of_its_private_module(
    owned: type[object] | Callable[..., object],
) -> None:
    assert getattr(yapypl, owned.__name__) is owned
