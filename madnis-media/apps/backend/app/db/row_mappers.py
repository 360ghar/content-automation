from __future__ import annotations

from typing import Any


def map_project_row(record: dict[str, Any]) -> dict[str, Any]:
    """Normalise a raw project DB row into a canonical dict.

    The database column is ``title`` and ownership is ``user_id``.
    This mapper always emits ``name`` (from ``title``) and ``owner_id``
    (from ``user_id``) so that downstream callers use consistent field names.
    """
    parsed = record.copy()
    parsed["owner_id"] = record.get("owner_id") or record.get("user_id")
    parsed["name"] = record.get("name") or record.get("title")
    return parsed


def map_asset_row(record: dict[str, Any]) -> dict[str, Any]:
    metadata = record.get("metadata") or {}
    status_value = metadata.get("status")
    if not status_value:
        status_value = "complete" if record.get("approved") else "pending"

    return {
        "id": record.get("id"),
        "project_id": record.get("project_id"),
        "asset_type": record.get("asset_type"),
        "status": status_value,
        "file_url": record.get("file_url") or record.get("file_path"),
        "thumbnail_url": metadata.get("thumbnail_url"),
        "generation_prompt": record.get("generation_prompt"),
        "full_generation_prompt": record.get("full_generation_prompt"),
        "quality_score": record.get("quality_score"),
        "qc_history": record.get("qc_history") or [],
        "metadata": metadata,
        "shot_id": metadata.get("shot_id"),
        "character_id": metadata.get("character_id"),
        "location_id": metadata.get("location_id"),
        "created_at": record.get("created_at"),
        "updated_at": record.get("updated_at"),
    }


def map_shot_row(record: dict[str, Any]) -> dict[str, Any]:
    """Normalise a raw shot DB row into a canonical dict.

    The ``id`` field is always populated from the database primary key
    (``record["id"]``).  The ``shot_id`` field is the business identifier
    for the shot within the script and may come from either the top-level
    ``shot_id`` column or the ``metadata.shot_id`` value.
    """
    metadata = record.get("metadata") or {}
    # Primary key: prefer the dedicated "id" column; fall back to "shot_id"
    # for rows that come from sources that only set the latter.
    raw_id = record.get("id") or record.get("shot_id")
    # Business identifier: prefer the dedicated "shot_id" column; fall back
    # to metadata.shot_id, and finally to the primary key.
    raw_shot_id = record.get("shot_id") or metadata.get("shot_id") or raw_id
    return {
        "id": str(raw_id),
        "project_id": record.get("project_id"),
        "shot_id": raw_shot_id,
        "shot_type": record.get("shot_type"),
        "duration_seconds": record.get("duration_seconds"),
        "camera_movement": record.get("camera_movement"),
        "characters_present": record.get("characters_present") or [],
        "location_id": record.get("location_id"),
        "action_description": record.get("action_description"),
        "status": record.get("status") or "pending",
        "order_index": record.get("order_index") or 0,
        "shot_prompt": record.get("shot_prompt"),
        "frame_generation_prompt": record.get("frame_generation_prompt"),
        "animation_prompt": record.get("animation_prompt"),
        "start_frame_id": record.get("start_frame_id"),
        "video_clip_id": record.get("video_clip_id"),
        "file_url": metadata.get("file_url"),
        "thumbnail_url": metadata.get("thumbnail_url"),
        "metadata": metadata,
        "shot": {
            "shot_id": raw_shot_id,
            "shot_type": record.get("shot_type"),
            "duration_seconds": record.get("duration_seconds"),
            "camera_movement": record.get("camera_movement"),
            "characters_present": record.get("characters_present") or [],
            "location_id": record.get("location_id"),
            "props_present": record.get("props_present") or [],
            "action_description": record.get("action_description"),
            "dialogue": record.get("dialogue") or [],
            "emotional_beat": record.get("emotional_beat"),
            "generation_strategy": record.get("generation_strategy") or {},
            "continuity_notes": record.get("continuity_notes") or [],
            "transition_out": record.get("transition_out"),
            "sfx_cues": record.get("sfx_cues") or [],
            "status": record.get("status") or "pending",
            "order_index": record.get("order_index") or 0,
        },
        "created_at": record.get("created_at"),
        "updated_at": record.get("updated_at"),
    }
