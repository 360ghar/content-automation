from __future__ import annotations

from datetime import UTC, datetime

from app.services.export_snapshot import (
    build_export_manifest,
    build_project_export_snapshot,
)


def test_build_export_manifest_uses_project_identity_and_timestamp() -> None:
    exported_at = datetime(2026, 3, 13, 12, 0, tzinfo=UTC)

    manifest = build_export_manifest(
        {"id": "project-123", "name": "Launch Film"},
        exported_at=exported_at,
    )

    assert manifest == {
        "project_id": "project-123",
        "project_name": "Launch Film",
        "exported_at": exported_at.isoformat(),
        "items": [],
    }


def test_build_project_export_snapshot_collects_exports_and_runtime_logs() -> None:
    snapshot = build_project_export_snapshot(
        {
            "assembled_video": {"storage_path": "projects/p1/assembled.mp4"},
            "color_graded_video": {"url": "file:///tmp/graded.mov"},
            "final_export": {"storage_path": "projects/p1/final.webm"},
            "live_generations": [{"shot_id": "shot-1"}],
            "audit_log": [{"phase": 1}],
            "generation_attempts": {},
        }
    )

    assert [(item.export_key, item.source_ref) for item in snapshot.assembly_outputs] == [
        ("assembled_video", "projects/p1/assembled.mp4"),
        ("color_graded_video", "file:///tmp/graded.mov"),
        ("final_export", "projects/p1/final.webm"),
    ]
    assert [item.archive_path for item in snapshot.assembly_outputs] == [
        "exports/assembled_video.mp4",
        "exports/color_graded_video.mov",
        "exports/final_export.webm",
    ]
    assert [(item.log_key, item.archive_path) for item in snapshot.runtime_logs] == [
        ("live_generations", "logs/live_generations.json"),
        ("audit_log", "logs/audit_log.json"),
    ]
