"""Public decorators available to project-local Tool modules."""

from __future__ import annotations

from typing import Any, Callable, TypeVar


ToolFunction = TypeVar("ToolFunction", bound=Callable[..., Any])


def tool(**metadata: Any) -> Callable[[ToolFunction], ToolFunction]:
    """Attach declarative Tool metadata without changing call behavior."""
    def decorate(function: ToolFunction) -> ToolFunction:
        setattr(function, "__trismind_tool__", dict(metadata))
        return function

    return decorate
