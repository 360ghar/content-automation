from __future__ import annotations

import asyncio

import pytest

from app.services.ideation_chat_service import make_snapshot_artifact_stream_handler


def _run(coro):
    return asyncio.run(coro)


def test_snapshot_artifact_stream_handler_emits_deltas_for_growing_snapshots(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[tuple[str, object, object]] = []

    async def fake_emit_artifact_delta(project_id: str, artifact_id: str, delta: str) -> None:
        _ = project_id
        events.append(("delta", artifact_id, delta))

    async def fake_emit_artifact_upsert(project_id: str, artifact: dict[str, object]) -> None:
        _ = project_id
        events.append(("upsert", artifact.get("id"), artifact.get("full_text")))

    monkeypatch.setattr(
        "app.services.ideation_chat_service.emit_artifact_delta",
        fake_emit_artifact_delta,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.emit_artifact_upsert",
        fake_emit_artifact_upsert,
    )

    handler = make_snapshot_artifact_stream_handler(
        project_id="project-1",
        artifact_id="artifact:chat:analysis:test",
        phase="ideation",
        title="Analyzing your idea...",
    )

    _run(handler("A cinematic opening"))
    _run(handler("A cinematic opening with dramatic tension"))
    _run(handler("Reset to a different draft"))

    assert events == [
        ("delta", "artifact:chat:analysis:test", "A cinematic opening"),
        ("delta", "artifact:chat:analysis:test", " with dramatic tension"),
        ("upsert", "artifact:chat:analysis:test", "Reset to a different draft"),
    ]
