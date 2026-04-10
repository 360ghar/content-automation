from __future__ import annotations

from copy import deepcopy
from typing import Any

from fastapi.encoders import jsonable_encoder


def normalize_bundle_context(context: dict[str, Any]) -> dict[str, Any]:
    # Use deepcopy to prevent mutation of the active pipeline context.
    # A shallow copy (dict(context)) leaves nested dicts/lists shared with
    # the caller, so modifications to the snapshot would corrupt the live
    # pipeline state.
    normalized = deepcopy(context)
    # Replace live CostTracker instance with its serialized dict form
    cost_tracker = normalized.get("cost_tracker")
    if cost_tracker is not None and hasattr(cost_tracker, "to_dict"):
        normalized["cost_tracker_data"] = cost_tracker.to_dict()
    normalized.pop("cost_tracker", None)
    if "shot_prompts" in normalized and "shot_queue" not in normalized:
        normalized["shot_queue"] = deepcopy(normalized.get("shot_prompts") or [])
    if "assets" in normalized and "asset_registry" not in normalized:
        normalized["asset_registry"] = deepcopy(normalized.get("assets") or {})
    if "video_clips" not in normalized:
        normalized["video_clips"] = []
    if "audio_assets" not in normalized:
        normalized["audio_assets"] = {"dialogue": [], "music": [], "sfx": []}
    return normalized


def build_bundle_snapshot_payload(
    *,
    status: Any,
    context: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": jsonable_encoder(status),
        "context": normalize_bundle_context(context),
    }
