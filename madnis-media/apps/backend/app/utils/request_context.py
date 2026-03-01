from __future__ import annotations

from contextvars import ContextVar
from typing import Any

_request_context: ContextVar[dict[str, Any]] = ContextVar("request_context", default={})


def get_request_context() -> dict[str, Any]:
    return _request_context.get().copy()


def set_request_context(context: dict[str, Any]) -> None:
    _request_context.set(context.copy())


def update_request_context(**kwargs: Any) -> None:
    context = get_request_context()
    context.update({key: value for key, value in kwargs.items() if value is not None})
    _request_context.set(context)


def clear_request_context() -> None:
    _request_context.set({})
