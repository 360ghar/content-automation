"""Shared storage path utilities."""

from __future__ import annotations

from pathlib import Path

from app.core.config import settings


def resolve_storage_root() -> Path:
    """Return the absolute path to the configured storage root, creating it if needed."""
    root = Path(settings.STORAGE_PATH).expanduser()
    if not root.is_absolute():
        root = (Path.cwd() / root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root
