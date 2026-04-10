from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

ArtifactDeltaEmitter = Callable[[str, str, str], Awaitable[None]]
ArtifactUpsertEmitter = Callable[[str, dict[str, Any]], Awaitable[None]]
SnapshotArtifactStreamHandler = Callable[[str], Awaitable[None]]


def _clip_preview_text(value: Any, limit: int = 320) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rstrip()}…"


def make_snapshot_artifact_stream_handler(
    *,
    project_id: str,
    artifact_id: str,
    phase: str,
    title: str,
    emit_artifact_delta: ArtifactDeltaEmitter,
    emit_artifact_upsert: ArtifactUpsertEmitter,
    artifact_kind: str = "text",
    artifact_defaults: dict[str, Any] | None = None,
) -> SnapshotArtifactStreamHandler:
    previous_snapshot = ""
    defaults = dict(artifact_defaults or {})

    async def handle_snapshot(snapshot: str) -> None:
        nonlocal previous_snapshot

        current_snapshot = str(snapshot or "")
        if not current_snapshot:
            return

        if current_snapshot.startswith(previous_snapshot):
            delta = current_snapshot[len(previous_snapshot) :]
            if delta:
                await emit_artifact_delta(project_id, artifact_id, delta)
        else:
            await emit_artifact_upsert(
                project_id,
                {
                    "id": artifact_id,
                    "phase": phase,
                    "title": title,
                    "status": "generating",
                    "artifact_kind": artifact_kind,
                    **defaults,
                    "preview_text": _clip_preview_text(current_snapshot),
                    "full_text": current_snapshot,
                },
            )

        previous_snapshot = current_snapshot

    return handle_snapshot
