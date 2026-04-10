from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

from fastapi.encoders import jsonable_encoder


def _timestamp_value(timestamp: datetime | None = None) -> str:
    return (timestamp or datetime.now(UTC)).isoformat()


def _json_safe(value: Any) -> Any:
    return jsonable_encoder(value)


def append_audit_log_entry(
    context: dict[str, Any],
    *,
    phase: int,
    action: str,
    phase_name: str,
    inputs: dict[str, Any] | None = None,
    outputs: dict[str, Any] | None = None,
    error: str | None = None,
    timestamp: datetime | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    stamp = _timestamp_value(timestamp)
    entry = {
        "phase": phase,
        "action": action,
        "phase_name": phase_name,
        "inputs": _json_safe(deepcopy(inputs or {})),
        "outputs": _json_safe(deepcopy(outputs or {})),
        "error_message": error,
        "timestamp": stamp,
        "created_at": stamp,
    }
    entry = {key: value for key, value in entry.items() if value is not None}
    audit_log = list(context.get("audit_log") or [])
    audit_log.append(entry)
    next_context = {
        **context,
        "audit_log": audit_log[-200:],
    }
    return next_context, entry


def append_prompt_version(
    context: dict[str, Any],
    *,
    prompt_id: str,
    prompt_snapshot: dict[str, Any],
    change_reason: str,
    user_feedback: str | None = None,
    timestamp: datetime | None = None,
) -> tuple[dict[str, Any], dict[str, Any], int]:
    prompt_versions = deepcopy(context.get("prompt_versions") or {})
    versions = list(prompt_versions.get(prompt_id) or [])
    version_number = len(versions) + 1
    entry = {
        "prompt_id": prompt_id,
        "version_number": version_number,
        "prompt_text": str(prompt_snapshot.get("prompt") or ""),
        "negative_prompt": (
            str(prompt_snapshot.get("negative_prompt"))
            if prompt_snapshot.get("negative_prompt")
            else None
        ),
        "generation_params": deepcopy(prompt_snapshot.get("generation_params") or {}),
        "references_used": deepcopy(prompt_snapshot.get("asset_references") or {}),
        "change_reason": change_reason,
        "user_feedback": user_feedback,
        "created_at": _timestamp_value(timestamp),
    }
    entry = {key: value for key, value in entry.items() if value is not None}
    versions.append(entry)
    prompt_versions[prompt_id] = versions[-500:]  # cap per-prompt history
    return (
        {
            **context,
            "prompt_versions": prompt_versions,
        },
        entry,
        version_number,
    )


def append_generation_attempt(
    context: dict[str, Any],
    *,
    target_key: str,
    status: str,
    prompt_text: str | None,
    full_prompt: str | None,
    generation_params: dict[str, Any],
    asset_payload: dict[str, Any],
    timestamp: datetime | None = None,
) -> tuple[dict[str, Any], dict[str, Any], int]:
    attempts_by_target = deepcopy(context.get("generation_attempts") or {})
    target_attempts = list(attempts_by_target.get(target_key) or [])
    attempt_number = len(target_attempts) + 1
    metadata = deepcopy(asset_payload.get("metadata") or {})
    entry = {
        "attempt_number": attempt_number,
        "status": status,
        "prompt_text": prompt_text,
        "negative_prompt": metadata.get("negative_prompt"),
        "full_prompt": full_prompt,
        "generation_params": deepcopy(generation_params or {}),
        "provider": metadata.get("provider") or asset_payload.get("provider"),
        "model": metadata.get("model"),
        "seed": metadata.get("seed"),
        "inference_time_ms": metadata.get("inference_time_ms"),
        "error_message": asset_payload.get("error"),
        "qc_score": metadata.get("qc_score"),
        "qc_issues": deepcopy(metadata.get("qc_issues") or []),
        "qc_suggestions": deepcopy(metadata.get("qc_suggestions") or []),
        "created_at": _timestamp_value(timestamp),
        "asset_url": asset_payload.get("url"),
    }
    entry = {key: value for key, value in entry.items() if value is not None}
    target_attempts.append(entry)
    attempts_by_target[target_key] = target_attempts[-500:]  # cap per-target history
    return (
        {
            **context,
            "generation_attempts": attempts_by_target,
        },
        entry,
        attempt_number,
    )


def append_pipeline_prompt(
    context: dict[str, Any],
    *,
    phase: str,
    prompt_type: str,
    prompt_text: str,
    entity_id: str | None = None,
    entity_type: str | None = None,
    metadata: dict[str, Any] | None = None,
    timestamp: datetime | None = None,
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    prompt_body = str(prompt_text or "").strip()
    if not prompt_body:
        return None

    entry = {
        "phase": phase,
        "prompt_type": prompt_type,
        "prompt_text": prompt_body,
        "entity_id": entity_id,
        "entity_type": entity_type,
        "metadata": deepcopy(metadata or {}),
        "created_at": _timestamp_value(timestamp),
    }
    prompt_feed = list(context.get("pipeline_prompt_feed") or [])
    prompt_feed.append(entry)
    return (
        {
            **context,
            "pipeline_prompt_feed": prompt_feed[-500:],
        },
        entry,
    )
