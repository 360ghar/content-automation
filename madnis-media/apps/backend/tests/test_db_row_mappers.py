from __future__ import annotations

from app.db.row_mappers import map_asset_row, map_project_row, map_shot_row


def test_map_project_row_preserves_compatibility_aliases() -> None:
    mapped = map_project_row({"id": "project-1", "user_id": "user-1", "title": "Launch Film"})

    assert mapped["owner_id"] == "user-1"
    assert mapped["name"] == "Launch Film"


def test_map_asset_row_normalizes_status_urls_and_related_ids() -> None:
    mapped = map_asset_row(
        {
            "id": "asset-1",
            "project_id": "project-1",
            "asset_type": "style_frame",
            "approved": False,
            "file_path": "/tmp/frame.png",
            "metadata": {
                "status": "processing",
                "thumbnail_url": "/tmp/frame-thumb.png",
                "shot_id": "shot-7",
            },
        }
    )

    assert mapped["status"] == "processing"
    assert mapped["file_url"] == "/tmp/frame.png"
    assert mapped["thumbnail_url"] == "/tmp/frame-thumb.png"
    assert mapped["shot_id"] == "shot-7"


def test_map_shot_row_builds_nested_shot_payload() -> None:
    mapped = map_shot_row(
        {
            "id": "db-shot-id",
            "project_id": "project-1",
            "shot_id": "shot_01",
            "shot_type": "wide",
            "duration_seconds": 5.0,
            "status": "pending",
            "order_index": 0,
            "metadata": {"file_url": "/tmp/shot.mp4"},
        }
    )

    assert mapped["id"] == "db-shot-id"
    assert mapped["file_url"] == "/tmp/shot.mp4"
    assert mapped["shot"]["shot_id"] == "shot_01"
    assert mapped["shot"]["status"] == "pending"
