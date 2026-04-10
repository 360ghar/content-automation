from __future__ import annotations

from datetime import UTC, datetime

from app.pipeline.bundle_snapshots import (
    build_bundle_snapshot_payload,
    normalize_bundle_context,
)
from app.pipeline.runtime_records import (
    append_audit_log_entry,
    append_generation_attempt,
    append_pipeline_prompt,
    append_prompt_version,
)


def test_normalize_bundle_context_adds_legacy_compatibility_defaults() -> None:
    context = normalize_bundle_context(
        {
            "shot_prompts": [{"shot_id": "shot-1"}],
            "assets": {"asset-1": {"type": "character"}},
        }
    )

    assert context["shot_queue"] == [{"shot_id": "shot-1"}]
    assert context["asset_registry"] == {"asset-1": {"type": "character"}}
    assert context["video_clips"] == []
    assert context["audio_assets"] == {"dialogue": [], "music": [], "sfx": []}


def test_build_bundle_snapshot_payload_serializes_status_and_normalized_context() -> None:
    payload = build_bundle_snapshot_payload(
        status={"current_phase": 3, "status": "running"},
        context={"shot_prompts": [{"shot_id": "shot-1"}]},
    )

    assert payload["status"] == {"current_phase": 3, "status": "running"}
    assert payload["context"]["shot_queue"] == [{"shot_id": "shot-1"}]


def test_append_audit_log_entry_caps_history_and_keeps_entry_shape() -> None:
    timestamp = datetime(2026, 3, 13, 12, 0, tzinfo=UTC)
    existing = {"audit_log": [{"phase": idx} for idx in range(200)]}

    next_context, entry = append_audit_log_entry(
        existing,
        phase=3,
        action="completed",
        phase_name="frame_generation",
        inputs={"prompt": "hero frame"},
        outputs={"image_count": 1},
        error=None,
        timestamp=timestamp,
    )

    assert len(next_context["audit_log"]) == 200
    assert next_context["audit_log"][-1] == entry
    assert entry["phase_name"] == "frame_generation"
    assert entry["timestamp"] == timestamp.isoformat()


def test_append_prompt_version_increments_version_number() -> None:
    timestamp = datetime(2026, 3, 13, 12, 0, tzinfo=UTC)

    next_context, entry, version_number = append_prompt_version(
        {"prompt_versions": {"shot-1": [{"version_number": 1}]}},
        prompt_id="shot-1",
        prompt_snapshot={
            "prompt": "A moonlit close-up",
            "generation_params": {"seed": 9},
            "asset_references": {"character": "asset-1"},
        },
        change_reason="regenerate",
        user_feedback="More contrast",
        timestamp=timestamp,
    )

    assert version_number == 2
    assert next_context["prompt_versions"]["shot-1"][-1] == entry
    assert entry["generation_params"] == {"seed": 9}
    assert entry["references_used"] == {"character": "asset-1"}


def test_append_generation_attempt_captures_provider_metadata() -> None:
    timestamp = datetime(2026, 3, 13, 12, 0, tzinfo=UTC)

    next_context, entry, attempt_number = append_generation_attempt(
        {},
        target_key="shot-1",
        status="completed",
        prompt_text="Hero reveal",
        full_prompt="Hero reveal with sparks",
        generation_params={"seed": 11},
        asset_payload={
            "url": "/videos/shot-1.mp4",
            "metadata": {
                "provider": "veo3",
                "model": "veo-3-fast",
                "seed": 11,
                "qc_score": 0.97,
            },
        },
        timestamp=timestamp,
    )

    assert attempt_number == 1
    assert next_context["generation_attempts"]["shot-1"][-1] == entry
    assert entry["provider"] == "veo3"
    assert entry["model"] == "veo-3-fast"
    assert entry["asset_url"] == "/videos/shot-1.mp4"


def test_append_pipeline_prompt_trims_empty_text_and_caps_feed() -> None:
    timestamp = datetime(2026, 3, 13, 12, 0, tzinfo=UTC)
    current = {"pipeline_prompt_feed": [{"prompt_type": "shot"} for _ in range(500)]}

    ignored = append_pipeline_prompt(
        {},
        phase="shot_prompt_building",
        prompt_type="shot",
        prompt_text="   ",
        entity_id=None,
        entity_type=None,
        metadata=None,
        timestamp=timestamp,
    )
    assert ignored is None

    next_context, entry = append_pipeline_prompt(
        current,
        phase="shot_prompt_building",
        prompt_type="shot",
        prompt_text="  A dramatic reveal  ",
        entity_id="shot-1",
        entity_type="shot",
        metadata={"seed": 5},
        timestamp=timestamp,
    )

    assert len(next_context["pipeline_prompt_feed"]) == 500
    assert next_context["pipeline_prompt_feed"][-1] == entry
    assert entry["prompt_text"] == "A dramatic reveal"
