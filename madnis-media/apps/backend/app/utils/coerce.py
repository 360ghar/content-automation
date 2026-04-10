"""Generic type-coercion and normalization utilities.

These helpers were extracted from ``app.agents.script`` so that any module
that needs safe type-casting (row mappers, orchestrator, etc.) can reuse
them without pulling in the entire script agent.
"""

from __future__ import annotations

import logging
import re
from copy import deepcopy
from typing import Any

logger = logging.getLogger(__name__)

NULL_SENTINELS = {"", "n/a", "na", "none", "null", "nil", "not applicable"}


# ---------------------------------------------------------------------------
# Scalar coercion
# ---------------------------------------------------------------------------


def normalize_optional_string(value: Any) -> str | None:
    """Return a stripped string, or ``None`` for null-like sentinels."""
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in NULL_SENTINELS:
        return None
    return text or None


def coerce_int(value: Any, default: int | None = None) -> int | None:
    """Best-effort cast to ``int``; returns *default* on failure."""
    if value is None:
        return default
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    text = normalize_optional_string(value)
    if text is None:
        return default
    try:
        return int(text)
    except (TypeError, ValueError):
        return default


def coerce_float(value: Any) -> float | None:
    """Best-effort cast to ``float``; returns ``None`` on failure."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text = normalize_optional_string(value)
    if text is None:
        return None
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def ensure_positive_duration(value: Any, fallback: float) -> float:
    """Coerce *value* to a positive float, falling back to *fallback*."""
    duration = coerce_float(value)
    if duration is None or duration <= 0:
        return fallback
    return duration


# ---------------------------------------------------------------------------
# Collection coercion
# ---------------------------------------------------------------------------


def normalize_string_list(value: Any) -> list[str]:
    """Normalise *value* into a list of non-empty strings."""
    if value is None:
        return []
    if isinstance(value, str):
        normalized = normalize_optional_string(value)
        return [normalized] if normalized else []
    if isinstance(value, (tuple, set)):
        value = list(value)
    if not isinstance(value, list):
        normalized = normalize_optional_string(value)
        return [normalized] if normalized else []

    items: list[str] = []
    for item in value:
        normalized = normalize_optional_string(item)
        if normalized:
            items.append(normalized)
    return items


def ensure_dict(value: Any) -> dict[str, Any]:
    """Return a deep copy of *value* if it is a ``dict``, else ``{}``."""
    return deepcopy(value) if isinstance(value, dict) else {}


def ensure_list(value: Any) -> list[Any]:
    """Return a deep copy of *value* if it is a ``list``, else wrap it."""
    if isinstance(value, list):
        return deepcopy(value)
    if value is None:
        return []
    return [deepcopy(value)]


# ---------------------------------------------------------------------------
# Identifier / alias helpers
# ---------------------------------------------------------------------------


def slugify_identifier(value: Any, fallback: str) -> str:
    """Convert *value* to a lowercase slug suitable for use as an ID."""
    text = str(value or "").strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    return slug or fallback


def register_alias(alias_map: dict[str, str], canonical_id: str, *values: Any) -> None:
    """Register several text forms of a name as aliases for *canonical_id*."""
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        alias_map[text] = canonical_id
        alias_map[text.lower()] = canonical_id
        alias_map[slugify_identifier(text, canonical_id)] = canonical_id


def resolve_reference(value: Any, aliases: dict[str, str]) -> str | None:
    """Look up *value* in *aliases*, returning the canonical ID or ``None``."""
    normalized = normalize_optional_string(value)
    if normalized is None:
        return None
    resolved = (
        aliases.get(normalized)
        or aliases.get(normalized.lower())
        or aliases.get(slugify_identifier(normalized, normalized))
    )
    if resolved is None:
        logger.warning(
            "Unresolved reference '%s' not found in known aliases; dropping",
            normalized,
        )
        return None
    return resolved


def resolve_reference_list(value: Any, aliases: dict[str, str]) -> list[str]:
    """Resolve each item in *value* through *aliases*, dropping unknowns."""
    resolved: list[str] = []
    for item in normalize_string_list(value):
        target = resolve_reference(item, aliases)
        if target:
            resolved.append(target)
    return resolved
