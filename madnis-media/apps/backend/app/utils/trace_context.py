"""Pipeline trace context for correlating log entries and events."""

import contextvars
import logging
from uuid import UUID

logger = logging.getLogger(__name__)

_current_run_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "pipeline_run_id", default=None
)
_current_project_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "pipeline_project_id", default=None
)


def set_trace_context(run_id: str | UUID, project_id: str | UUID) -> None:
    """Set the pipeline trace context for the current async task."""
    _current_run_id.set(str(run_id))
    _current_project_id.set(str(project_id))


def get_run_id() -> str | None:
    """Get the current pipeline run ID, or None if not in a pipeline context."""
    return _current_run_id.get()


def get_trace_project_id() -> str | None:
    """Get the current pipeline project ID."""
    return _current_project_id.get()


def clear_trace_context() -> None:
    """Clear trace context."""
    _current_run_id.set(None)
    _current_project_id.set(None)


def trace_extra() -> dict:
    """Return a dict suitable for logging `extra` kwarg with trace context."""
    run_id = get_run_id()
    project_id = get_trace_project_id()
    extra: dict = {}
    if run_id:
        extra["run_id"] = run_id[:8]
    if project_id:
        extra["project_id"] = project_id[:8]
    return extra
