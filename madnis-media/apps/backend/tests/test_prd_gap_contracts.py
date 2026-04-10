from __future__ import annotations

import asyncio
import io
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4
from zipfile import ZipFile

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.db import get_asset_repository, get_project_repository, get_shot_repository
from app.db.repository import BaseRepository
from app.main import app
from app.models import (
    CharacterDefinition,
    Costume,
    Demographics,
    FacialFeatures,
    HairDescription,
    LocationCategory,
    LocationDefinition,
    MasterScript,
    ProjectMetadata,
    ShotDefinition,
    ShotType,
    StyleGuide,
)
from app.pipeline.bundle_store import ProductionBundleStore
from app.pipeline.orchestrator import (
    PipelineOrchestrator,
    PipelineStatus,
    get_pipeline_orchestrator,
)
from app.pipeline.phases import (
    Phase,
    Phase2_AssetGeneration,
    Phase3_ShotPromptBuilding,
    Phase5_VideoGeneration,
    PipelineScope,
    PipelineStage,
)
from app.services import project_details_service as project_details_module
from app.services.media_pipeline_service import GeneratedMediaAsset, MediaPipelineService
from app.utils import websocket as websocket_events
from app.utils.request_context import clear_request_context, set_request_context
from app.utils.websocket import ASSET_QC_RESULT, SHOT_FAILED
from tests.test_api_contracts import _create_project, _signup_and_token

PNG_BYTES = b"\x89PNG\r\n\x1a\nstub-png"


def _run(coro):
    return asyncio.run(coro)


def test_prompt_endpoints_support_list_patch_and_regenerate(client: TestClient) -> None:
    token = _signup_and_token(client, "prompts@example.com")
    project_id = _create_project(client, token, "Prompt Contract")
    headers = {"Authorization": f"Bearer {token}"}

    shot_id = "shot_001"
    orchestrator = get_pipeline_orchestrator()
    _run(
        orchestrator.update_context(
            UUID(project_id),
            {
                "shot_prompts": [
                    {
                        "shot_id": shot_id,
                        "prompt": "Wide establishing shot of the market",
                        "generation_params": {},
                        "asset_references": {},
                    }
                ]
            },
        )
    )

    listed = client.get(f"/projects/{project_id}/prompts", headers=headers)
    assert listed.status_code == 200, listed.text
    listed_payload = listed.json()
    assert listed_payload["total"] == 1
    assert listed_payload["items"][0]["id"] == shot_id

    patched = client.patch(
        f"/projects/{project_id}/prompts/{shot_id}",
        headers=headers,
        json={"text": "Close-up shot with stronger depth of field"},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["text"] == "Close-up shot with stronger depth of field"

    regenerated = client.post(
        f"/projects/{project_id}/prompts/{shot_id}/regenerate",
        headers=headers,
        json={"feedback": "Push lighting contrast and keep subject centered"},
    )
    assert regenerated.status_code == 200, regenerated.text
    prompt_payload = regenerated.json()["data"]["prompt"]
    params = prompt_payload["generation_params"]
    assert params["regenerate_requested"] is True
    assert params["regenerate_feedback"] == "Push lighting contrast and keep subject centered"

    details = client.get(
        f"/projects/{project_id}/prompts/{shot_id}/details",
        headers=headers,
    )
    assert details.status_code == 200, details.text
    assert details.json()["current"]["id"] == shot_id
    assert details.json()["current"]["text"]


def test_base_repository_update_preserves_not_found_error() -> None:
    class _EmptyUpdateTable:
        def update(self, _data: dict[str, Any]) -> "_EmptyUpdateTable":
            return self

        def eq(self, _column: str, _value: str) -> "_EmptyUpdateTable":
            return self

        def execute(self):
            return type("Response", (), {"data": []})()

    class _SupabaseStub:
        def table(self, _name: str) -> _EmptyUpdateTable:
            return _EmptyUpdateTable()

        @property
        def client(self):
            return self

        @property
        def admin_client(self):
            return self

    class _DummyRepository(BaseRepository[dict[str, Any]]):
        def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
            return record

    repo = _DummyRepository(_SupabaseStub(), "dummy")

    with pytest.raises(NotFoundError) as exc_info:
        _run(repo.update(uuid4(), {"name": "updated"}))

    assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND


def test_base_repository_defaults_to_request_scoped_client_when_token_present() -> None:
    class _TableStub:
        pass

    class _ScopedClient:
        def __init__(self, marker: str) -> None:
            self.marker = marker

        def table(self, _name: str) -> str:
            return self.marker

    class _SupabaseStub:
        def __init__(self) -> None:
            self.client = _ScopedClient("anon")
            self.admin_client = _ScopedClient("admin")
            self.scoped_tokens: list[str] = []

        def create_user_scoped_client(self, access_token: str) -> _ScopedClient:
            self.scoped_tokens.append(access_token)
            return _ScopedClient(f"scoped:{access_token}")

    class _DummyRepository(BaseRepository[dict[str, Any]]):
        def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
            return record

    supabase = _SupabaseStub()
    repo = _DummyRepository(supabase, "dummy")

    clear_request_context()
    assert repo._table() == "anon"

    set_request_context({"access_token": "token-123"})
    assert repo._table() == "scoped:token-123"
    assert supabase.scoped_tokens == ["token-123"]

    clear_request_context()


def test_project_scoped_asset_upload_updates_pipeline_context(client: TestClient) -> None:
    token = _signup_and_token(client, "asset-sync@example.com")
    project_id = _create_project(client, token, "Asset Sync")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        f"/projects/{project_id}/assets/upload",
        headers=headers,
        data={"type": "style_frame"},
        files={"file": ("seed.png", PNG_BYTES, "image/png")},
    )
    assert created.status_code == 200, created.text
    asset_id = created.json()["asset"]["id"]

    orchestrator = get_pipeline_orchestrator()
    _run(
        orchestrator.update_context(
            UUID(project_id),
            {
                "asset_registry": {
                    "style_frames": [
                        {
                            "id": asset_id,
                            "url": "old/style/path.png",
                            "metadata": {"source_id": asset_id},
                        }
                    ]
                },
                "shot_prompts": [
                    {
                        "shot_id": "shot-sync-1",
                        "prompt": "Use the style frame as global reference",
                        "asset_references": {
                            "style_frame": {
                                "id": asset_id,
                                "url": "old/style/path.png",
                            }
                        },
                    }
                ],
            },
        )
    )

    replaced = client.post(
        f"/projects/{project_id}/assets/{asset_id}/upload",
        headers=headers,
        files={"file": ("replacement.png", PNG_BYTES + b"-replacement", "image/png")},
    )
    assert replaced.status_code == 200, replaced.text

    refreshed_context = _run(orchestrator.get_context(UUID(project_id)))
    registry_entry = refreshed_context["asset_registry"]["style_frames"][0]
    prompt_reference = refreshed_context["shot_prompts"][0]["asset_references"]["style_frame"]

    assert "replacement.png" in registry_entry["url"]
    assert "replacement.png" in prompt_reference["url"]


def test_bundle_store_round_trip_supports_restart_recovery(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))
    project_id = uuid4()

    store = ProductionBundleStore()
    status = PipelineStatus(
        current_phase=Phase.SHOT_PROMPT_BUILDING,
        status="paused",
        started_at=datetime.now(UTC).isoformat(),
    )
    context = {
        "shot_prompts": [{"shot_id": "shot_restart", "prompt": "Recovered prompt"}],
        "asset_registry": {"style_frames": []},
    }

    store.save(project_id, status=status.model_dump(), context=context, reason="test_persist")
    loaded = store.load(project_id)
    assert loaded is not None
    assert loaded["status"]["status"] == "paused"
    assert loaded["context"]["shot_prompts"][0]["shot_id"] == "shot_restart"

    recovered_orchestrator = PipelineOrchestrator()
    recovered = _run(recovered_orchestrator.get_context(project_id))
    assert recovered["shot_prompts"][0]["shot_id"] == "shot_restart"


def test_bundle_store_quarantines_corrupt_latest_and_recovers_history(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))
    project_id = uuid4()

    store = ProductionBundleStore()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
        status_revision=3,
    )
    context = {"creative_brief": {"title": "Recovered"}}

    store.save(project_id, status=status.model_dump(mode="json"), context=context, reason="seed")
    store._latest_path(project_id).write_text("{not-json")

    loaded = store.load(project_id)
    quarantine_dir = store._quarantine_path(project_id)

    assert loaded is not None
    assert loaded["status"]["status_revision"] == 3
    assert quarantine_dir.exists()
    assert any(item.name.endswith(".json") for item in quarantine_dir.iterdir())


def test_asset_qc_retries_delete_rejected_uploaded_images(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    phase = Phase2_AssetGeneration()
    phase.max_qc_retries = 2
    deleted_paths: list[tuple[str, str]] = []
    attempts = {"count": 0}

    class FakeSupabase:
        async def delete_file(self, bucket: str, path: str) -> None:
            deleted_paths.append((bucket, path))

    async def fake_generator(_feedback: str | None) -> dict[str, Any]:
        attempts["count"] += 1
        return {
            "url": f"https://cdn.example/{attempts['count']}.png",
            "storage_path": f"project/style_frames/{attempts['count']}.png",
            "metadata": {},
        }

    async def fake_qc(_url: str | None, _specification: dict[str, Any]) -> dict[str, Any]:
        if attempts["count"] == 1:
            return {
                "passed": False,
                "score": 40,
                "issues": ["off brief"],
                "suggestions": ["retry"],
            }
        return {
            "passed": True,
            "score": 90,
            "issues": [],
            "suggestions": [],
        }

    monkeypatch.setattr(settings, "QC_ENABLED", True)
    monkeypatch.setattr("app.pipeline.phases.get_supabase", lambda: FakeSupabase())
    monkeypatch.setattr(phase, "_evaluate_asset_qc", fake_qc)
    phase._qc_enabled = True

    result = _run(
        phase._generate_with_qc(
            fake_generator,
            {"asset_type": "style_frame"},
            "style frame",
        )
    )

    assert result is not None
    assert result["storage_path"] == "project/style_frames/2.png"
    assert deleted_paths == [(settings.SUPABASE_STORAGE_BUCKET, "project/style_frames/1.png")]


def test_video_qc_retries_delete_rejected_local_clips(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    phase = Phase5_VideoGeneration()
    phase.max_qc_retries = 2
    attempts = {"count": 0}

    def make_clip(name: str) -> dict[str, Any]:
        target = tmp_path / name
        target.write_bytes(b"video")
        return {
            "url": target.relative_to(tmp_path).as_posix(),
            "storage_path": target.relative_to(tmp_path).as_posix(),
            "metadata": {},
        }

    async def fake_generate_clip(*_args, **_kwargs) -> dict[str, Any]:
        attempts["count"] += 1
        return make_clip(f"clip-{attempts['count']}.mp4")

    async def fake_video_qc(_clip: dict[str, Any], _frame: dict[str, Any]) -> dict[str, Any]:
        if attempts["count"] == 1:
            return {
                "passed": False,
                "score": 40,
                "issues": ["too static"],
                "suggestions": ["increase motion"],
            }
        return {
            "passed": True,
            "score": 88,
            "issues": [],
            "suggestions": [],
        }

    monkeypatch.setattr(settings, "QC_ENABLED", True)
    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))
    monkeypatch.setattr(phase, "_generate_video_clip", fake_generate_clip)
    monkeypatch.setattr(phase, "_evaluate_video_qc", fake_video_qc)
    phase._qc_enabled = True

    result = _run(
        phase._generate_video_clip_with_qc(
            {"shot_id": "shot-1", "metadata": {"shot_type": "wide"}, "url": "frame.png"},
            None,
            "project-1",
        )
    )

    assert result["storage_path"] == "clip-2.mp4"
    assert not (tmp_path / "clip-1.mp4").exists()
    assert (tmp_path / "clip-2.mp4").exists()


def test_video_provider_fallback_order(monkeypatch) -> None:
    monkeypatch.setattr(settings, "VEO3_API_URL", "https://veo.example")
    monkeypatch.setattr(settings, "VEO3_API_KEY", "veo-key")
    monkeypatch.setattr(settings, "VIDEO_PROVIDER_API_URL", "https://video.example")
    monkeypatch.setattr(settings, "VIDEO_PROVIDER_API_KEY", "video-key")
    monkeypatch.setattr(settings, "VIDEO_PROVIDER_FALLBACK_API_URL", None)

    service = MediaPipelineService()
    calls: list[str] = []

    async def fake_request_media_payload(**kwargs):
        provider = str(kwargs.get("provider"))
        calls.append(provider)
        if provider == "veo3":
            raise RuntimeError("primary unavailable")
        return GeneratedMediaAsset(
            bytes_data=b"video",
            extension="mp4",
            provider="video_provider",
            metadata={"ok": True},
        )

    monkeypatch.setattr(service, "_request_media_payload", fake_request_media_payload)

    generated = _run(
        service.generate_video_clip(
            prompt="A cinematic tracking shot",
            duration_seconds=4.0,
            start_frame_url=None,
            shot_id="shot_fallback",
        )
    )
    _run(service.close())

    assert calls == ["veo3", "video_provider"]
    assert generated.provider == "video_provider"


def _baby_flying_master_script() -> MasterScript:
    """Return a 'Baby Flying' MasterScript for prompt generation tests."""
    return MasterScript(
        metadata=ProjectMetadata(
            title="Sky Baby",
            logline="A curious baby discovers it can fly and explores a magical cloudscape.",
            overall_tone="whimsical, warm, dreamlike",
            target_duration=60.0,
        ),
        style_guide=StyleGuide(
            visual_aesthetic="Pixar-style 3D animation with soft pastel colors, warm golden-hour lighting",
        ),
        characters={
            "baby_luna": CharacterDefinition(
                character_id="baby_luna",
                name="Luna",
                role="protagonist",
                demographics=Demographics(age="1", gender="female", body_type="chubby baby"),
                facial_features=FacialFeatures(
                    skin_tone="warm peach",
                    eye_color="bright hazel",
                    eye_shape="round wide",
                    distinguishing_features=["rosy cheeks", "button nose"],
                ),
                hair=HairDescription(
                    color="light brown", texture="wispy", length="short baby curls"
                ),
                default_costume=Costume(
                    description="soft lavender onesie with gold star patterns",
                    items=["star-patterned onesie", "tiny socks"],
                ),
                voice_description="Happy baby giggles and coos, occasional excited squeals",
            ),
            "cloud_bear": CharacterDefinition(
                character_id="cloud_bear",
                name="Nimbus",
                role="supporting",
                demographics=Demographics(age="ageless", gender="neutral"),
                facial_features=FacialFeatures(
                    skin_tone="soft white cloud",
                    eye_color="sky blue",
                ),
                default_costume=Costume(
                    description="Made entirely of fluffy white cumulus cloud",
                ),
                voice_description="Gentle rumbling purrs and soft wind-chime sounds",
            ),
        },
        locations={
            "nursery": LocationDefinition(
                location_id="nursery",
                name="Luna's Nursery",
                category=LocationCategory.interior,
                description="Warm cozy nursery with pale yellow walls, a white crib with a star mobile, scattered plush toys, and soft lamplight.",
                ambient_mood="warm, inviting",
            ),
            "cloudscape": LocationDefinition(
                location_id="cloudscape",
                name="Magical Cloudscape",
                category=LocationCategory.exterior,
                description="Dreamy sky world above the clouds with pastel pink and lavender clouds, rainbow rivers, and cotton-candy mountains.",
                ambient_mood="awe, wonder, freedom",
            ),
        },
        shots=[
            ShotDefinition(
                shot_id="shot_001",
                shot_type=ShotType.establishing_wide,
                duration_seconds=5.0,
                characters_present=["baby_luna"],
                location_id="nursery",
                action_description="Camera slowly drifts over nursery, settling on crib with Luna reaching for mobile",
                order_index=0,
            ),
            ShotDefinition(
                shot_id="shot_002",
                shot_type=ShotType.close_up,
                duration_seconds=4.0,
                characters_present=["baby_luna"],
                location_id="nursery",
                action_description="Luna's tiny hands grasp at dangling star, her eyes widen with wonder",
                order_index=1,
            ),
            ShotDefinition(
                shot_id="shot_003",
                shot_type=ShotType.medium_shot,
                duration_seconds=6.0,
                characters_present=["baby_luna"],
                location_id="nursery",
                action_description="Luna lifts off the mattress, giggling, feet dangling as she floats upward through sparkles",
                order_index=2,
            ),
            ShotDefinition(
                shot_id="shot_004",
                shot_type=ShotType.establishing_wide,
                duration_seconds=8.0,
                characters_present=["baby_luna"],
                location_id="cloudscape",
                action_description="Camera reveals vast magical cloudscape as Luna emerges through clouds, spinning slowly in delight",
                order_index=3,
            ),
            ShotDefinition(
                shot_id="shot_005",
                shot_type=ShotType.medium_shot,
                duration_seconds=8.0,
                characters_present=["baby_luna", "cloud_bear"],
                location_id="cloudscape",
                action_description="Nimbus materializes from a cloud, nuzzling Luna gently. She grabs his fluffy ear and they soar together",
                order_index=4,
            ),
            ShotDefinition(
                shot_id="shot_006",
                shot_type=ShotType.aerial,
                duration_seconds=10.0,
                characters_present=["baby_luna", "cloud_bear"],
                location_id="cloudscape",
                action_description="Wide aerial tracking shot: Luna rides on Nimbus over rainbow rivers and cotton candy mountains",
                order_index=5,
            ),
            ShotDefinition(
                shot_id="shot_007",
                shot_type=ShotType.close_up,
                duration_seconds=7.0,
                characters_present=["baby_luna", "cloud_bear"],
                location_id="cloudscape",
                action_description="Gentle wind picks up. Luna's expression shifts to uncertainty. Nimbus wraps around her protectively",
                emotional_beat="tenderness, protection",
                order_index=6,
            ),
            ShotDefinition(
                shot_id="shot_008",
                shot_type=ShotType.medium_shot,
                duration_seconds=12.0,
                characters_present=["baby_luna"],
                location_id="nursery",
                action_description="Luna floats down through the window, lands softly in crib clutching a tiny glowing cloud. She yawns and closes her eyes, smiling",
                emotional_beat="peaceful closure",
                order_index=7,
            ),
        ],
    )


def test_shot_prompt_building_uses_current_character_schema_fields() -> None:
    """Build shot prompts for 'Baby Flying' and verify character details appear."""
    phase = Phase3_ShotPromptBuilding()
    master_script = _baby_flying_master_script()

    result = _run(
        phase.execute(
            uuid4(),
            {
                "master_script": master_script.model_dump(),
                "asset_registry": {},
            },
        )
    )

    assert result.success is True
    assert result.data is not None
    prompts = result.data["shot_prompts"]
    assert len(prompts) == 8, f"Expected 8 shot prompts for Baby Flying, got {len(prompts)}"

    # Shot 1: nursery establishing — should mention Luna's key traits
    prompt_001 = prompts[0]["prompt"]
    assert "Luna" in prompt_001 or "baby" in prompt_001.lower()
    assert "nursery" in prompt_001.lower() or "crib" in prompt_001.lower()

    # Shot 3: Luna lifts off — should have character details
    prompt_003 = prompts[2]["prompt"]
    assert (
        "star" in prompt_003.lower()
        or "onesie" in prompt_003.lower()
        or "lavender" in prompt_003.lower()
    )

    # Shot 5: both characters present — should mention Nimbus
    prompt_005 = prompts[4]["prompt"]
    assert "nimbus" in prompt_005.lower() or "cloud" in prompt_005.lower()

    # Shot 6: aerial over cloudscape
    prompt_006 = prompts[5]["prompt"]
    assert (
        "aerial" in prompt_006.lower()
        or "rainbow" in prompt_006.lower()
        or "cotton" in prompt_006.lower()
    )

    # Shot 8: return to nursery — final resolution
    prompt_008 = prompts[7]["prompt"]
    assert "nursery" in prompt_008.lower() or "crib" in prompt_008.lower()


def test_realtime_contract_event_names_are_stable() -> None:
    assert ASSET_QC_RESULT == "asset_qc_result"
    assert SHOT_FAILED == "shot_failed"


def test_prompt_details_include_version_history_after_prompt_edit(client: TestClient) -> None:
    token = _signup_and_token(client, "prompt-versions@example.com")
    project_id = _create_project(client, token, "Prompt Versions")
    headers = {"Authorization": f"Bearer {token}"}

    shot_id = "shot_versions_001"
    orchestrator = get_pipeline_orchestrator()
    _run(
        orchestrator.update_context(
            UUID(project_id),
            {
                "shot_prompts": [
                    {
                        "shot_id": shot_id,
                        "prompt": "Wide shot of a rooftop garden at dawn",
                        "negative_prompt": "low quality",
                        "generation_params": {"seed": 12},
                        "asset_references": {},
                    }
                ]
            },
        )
    )

    patched = client.patch(
        f"/projects/{project_id}/prompts/{shot_id}",
        headers=headers,
        json={"text": "Close-up of dew on leaves with the skyline behind"},
    )
    assert patched.status_code == 200, patched.text

    details = client.get(
        f"/projects/{project_id}/prompts/{shot_id}/details",
        headers=headers,
    )
    assert details.status_code == 200, details.text
    payload = details.json()

    assert payload["current"]["text"] == "Close-up of dew on leaves with the skyline behind"
    assert payload["versions"], "prompt history should preserve prior versions after edits"
    assert payload["versions"][0]["prompt_text"] == "Wide shot of a rooftop garden at dawn"


def test_pipeline_status_exposes_live_generations_from_backend_context(
    client: TestClient,
) -> None:
    token = _signup_and_token(client, "live-status@example.com")
    project_id = _create_project(client, token, "Live Status")
    headers = {"Authorization": f"Bearer {token}"}

    project_repo = app.dependency_overrides[get_project_repository]()
    live_item = {
        "key": "frame_generation:frame:shot_001",
        "run_id": "run-live-status",
        "node_id": "node-frame-shot-001",
        "sequence": 7,
        "phase": "frame_generation",
        "item_type": "frame",
        "item_id": "shot_001",
        "item_name": "Frame 1 of 3",
        "status": "generating",
        "progress": 33.3,
        "prompt_text": "Low-angle shot of the hero entering the alley",
        "stream_text": "Low-angle shot of the hero entering the alley",
        "visibility": "default",
    }

    _run(
        get_pipeline_orchestrator().update_context(
            UUID(project_id),
            {"live_generations": [live_item]},
        )
    )
    project_repo.rows[project_id]["pipeline_status"] = PipelineStatus(
        run_id="run-live-status",
        current_phase=Phase.FRAME_GENERATION,
        phase_progress=0.33,
        overall_progress=0.55,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    ).model_dump(mode="json")

    response = client.get(f"/projects/{project_id}/pipeline/status", headers=headers)
    assert response.status_code == 200, response.text
    payload = response.json()

    assert payload["status"] == "running"
    assert payload["run_id"] == "run-live-status"
    assert payload["live_generations"], "persisted live generation items should hydrate the UI"
    assert payload["live_generations"][0]["item_id"] == "shot_001"
    assert payload["live_generations"][0]["prompt_text"] == live_item["prompt_text"]
    assert payload["live_generations"][0]["node_id"] == "node-frame-shot-001"
    assert payload["live_generations"][0]["sequence"] == 7
    assert payload["live_generations"][0]["visibility"] == "default"


def test_pipeline_status_exposes_stage_scope_fields(
    client: TestClient,
) -> None:
    token = _signup_and_token(client, "stage-status@example.com")
    project_id = _create_project(client, token, "Stage Status")
    headers = {"Authorization": f"Bearer {token}"}

    project_repo = app.dependency_overrides[get_project_repository]()
    project_repo.rows[project_id]["pipeline_status"] = PipelineStatus(
        current_phase=Phase.FRAME_GENERATION,
        phase_progress=0.5,
        overall_progress=0.7,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
        current_stage=PipelineStage.IMAGES,
        completed_stages=[PipelineStage.SCRIPTS, PipelineStage.PROMPTS],
        scope=PipelineScope(
            target_stage=PipelineStage.VIDEOS,
            skip_audio=True,
            aspect_ratio="9:16",
            resolution="720p",
            frame_rate=30,
            target_duration=22,
        ),
    ).model_dump(mode="json")

    response = client.get(f"/projects/{project_id}/pipeline/status", headers=headers)
    assert response.status_code == 200, response.text
    payload = response.json()

    assert payload["current_stage"] == "images"
    assert payload["completed_stages"] == ["scripts", "prompts"]
    assert payload["scope"] == {
        "target_stage": "videos",
        "skip_audio": True,
        "aspect_ratio": "9:16",
        "resolution": "720p",
        "frame_rate": 30,
        "target_duration": 22.0,
        "qc_required": False,
        "require_approval": False,
    }


def test_project_details_exposes_live_packet_with_artifacts(
    client: TestClient,
) -> None:
    token = _signup_and_token(client, "details-live-packet@example.com")
    project_id = _create_project(client, token, "Live Packet")
    headers = {"Authorization": f"Bearer {token}"}

    project_repo = app.dependency_overrides[get_project_repository]()
    asset_repo = app.dependency_overrides[get_asset_repository]()
    shot_repo = app.dependency_overrides[get_shot_repository]()
    project_details_module._project_details_service = project_details_module.ProjectDetailsService(
        project_repo=project_repo,
        asset_repo=asset_repo,
        shot_repo=shot_repo,
    )
    live_item = {
        "key": "script_generation:shot_expansion:shot_expansion",
        "run_id": "run-details-live-packet",
        "node_id": "node-shot-expansion",
        "sequence": 11,
        "phase": "script_generation",
        "item_type": "shot_expansion",
        "item_id": "shot_expansion",
        "item_name": "Refining beats and shot details",
        "status": "generating",
        "progress": 66.7,
        "prompt_text": "A tense chase through Mumbai at dawn",
        "stream_text": "Expanding shot list with character, action, and continuity detail",
        "updated_at": datetime.now(UTC).isoformat(),
        "visibility": "default",
    }
    artifact = {
        "id": "artifact-script-001",
        "run_id": "run-details-live-packet",
        "node_id": "node-shot-expansion",
        "sequence": 12,
        "phase": "script_generation",
        "source_type": "phase_item",
        "source_id": "shot_expansion",
        "artifact_kind": "text",
        "title": "Refining beats and shot details",
        "status": "generating",
        "preview_text": "Expanding shot list with character, action, and continuity detail",
        "full_text": "Expanding shot list with character, action, and continuity detail",
        "created_at": datetime.now(UTC).isoformat(),
        "updated_at": datetime.now(UTC).isoformat(),
        "visibility": "default",
        "parent_artifact_id": "artifact-script-parent",
    }

    _run(
        get_pipeline_orchestrator().update_context(
            UUID(project_id),
            {
                "live_generations": [live_item],
                "artifacts": [artifact],
            },
        )
    )
    project_repo.rows[project_id]["pipeline_status"] = PipelineStatus(
        run_id="run-details-live-packet",
        current_phase=Phase.SCRIPT_GENERATION,
        phase_progress=0.67,
        overall_progress=0.42,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    ).model_dump(mode="json")

    response = client.get(f"/projects/{project_id}/details", headers=headers)
    assert response.status_code == 200, response.text
    payload = response.json()

    assert payload["live_packet"]["current_phase"] == "script_generation"
    assert payload["live_packet"]["run_id"] == "run-details-live-packet"
    assert payload["live_packet"]["overall_progress"] == pytest.approx(0.42)
    assert payload["live_packet"]["live_generations"][0]["item_name"] == live_item["item_name"]
    assert payload["live_packet"]["live_generations"][0]["node_id"] == "node-shot-expansion"
    assert payload["live_packet"]["live_generations"][0]["sequence"] == 11
    assert payload["live_packet"]["artifacts"][0]["id"] == artifact["id"]
    assert payload["live_packet"]["artifacts"][0]["artifact_kind"] == "text"
    assert payload["live_packet"]["artifacts"][0]["node_id"] == "node-shot-expansion"
    assert payload["live_packet"]["artifacts"][0]["sequence"] == 12
    assert payload["live_packet"]["artifacts"][0]["visibility"] == "default"
    assert payload["live_packet"]["artifacts"][0]["parent_artifact_id"] == "artifact-script-parent"


def test_artifact_events_persist_assembled_text_and_media_urls(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))
    store = ProductionBundleStore()
    monkeypatch.setattr(websocket_events, "_bundle_store", store)

    sent_messages: list[dict[str, Any]] = []

    async def fake_broadcast(project_id: str, message: dict[str, Any]) -> None:
        _ = project_id
        sent_messages.append(message)

    monkeypatch.setattr(websocket_events.manager, "broadcast_to_project", fake_broadcast)

    project_id = str(uuid4())
    artifact_id = "artifact:script_generation:structure"
    store.save(
        UUID(project_id),
        status={
            "run_id": "run-artifact-events",
            "current_phase": "script_generation",
            "current_stage": "scripts",
            "status": "running",
        },
        context={"event_sequence": 0},
        reason="seed",
    )

    _run(
        websocket_events.emit_artifact_upsert(
            project_id=project_id,
            artifact={
                "id": artifact_id,
                "node_id": "node-script-structure",
                "phase": "script_generation",
                "source_type": "phase_item",
                "source_id": "structure",
                "artifact_kind": "text",
                "title": "Building story structure",
                "status": "generating",
                "preview_text": "Generating structured story beats",
                "visibility": "default",
            },
        )
    )
    _run(websocket_events.emit_artifact_delta(project_id, artifact_id, "A"))
    _run(websocket_events.emit_artifact_delta(project_id, artifact_id, " cinematic opening"))
    _run(
        websocket_events.emit_artifact_complete(
            project_id=project_id,
            artifact_id=artifact_id,
            artifact={
                "status": "complete",
                "preview_text": "A cinematic opening",
                "url": "projects/demo/start_frames/shot_001.png",
                "thumbnail_url": "projects/demo/start_frames/shot_001_thumb.png",
            },
        )
    )

    snapshot = store.load(UUID(project_id))
    assert snapshot is not None
    persisted_artifacts = snapshot["context"]["artifacts"]
    assert persisted_artifacts[0]["id"] == artifact_id
    assert persisted_artifacts[0]["run_id"] == "run-artifact-events"
    assert persisted_artifacts[0]["node_id"] == "node-script-structure"
    assert persisted_artifacts[0]["sequence"] == 4
    assert persisted_artifacts[0]["visibility"] == "default"
    assert persisted_artifacts[0]["full_text"] == "A cinematic opening"
    assert persisted_artifacts[0]["status"] == "complete"
    assert persisted_artifacts[0]["url"] == "projects/demo/start_frames/shot_001.png"
    assert (
        persisted_artifacts[0]["thumbnail_url"] == "projects/demo/start_frames/shot_001_thumb.png"
    )
    assert [message["type"] for message in sent_messages] == [
        "artifact_upsert",
        "artifact_delta",
        "artifact_delta",
        "artifact_complete",
    ]
    assert sent_messages[0]["payload"]["run_id"] == "run-artifact-events"
    assert sent_messages[0]["payload"]["node_id"] == "node-script-structure"
    assert sent_messages[0]["payload"]["sequence"] == 1
    assert sent_messages[1]["payload"]["sequence"] == 2
    assert sent_messages[1]["payload"]["updated_at"]
    assert sent_messages[2]["payload"]["sequence"] == 3
    assert sent_messages[3]["payload"]["sequence"] == 4


def test_script_agent_generate_structure_streams_preview_snapshots_for_structured_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.agents.schemas import CreativeBrief
    from app.agents.script import ScriptAgent

    agent = ScriptAgent(model_name="test-model", base_url="https://example.test/v1", api_key="test")

    class FakeStreamedRunResult:
        async def stream_output(self, *, debounce_by: float | None = 0.1):
            _ = debounce_by
            yield {
                "metadata": {"title": "Streaming Test"},
                "style_guide": {"visual_aesthetic": "cinematic"},
                "shots": [],
            }
            yield {
                "metadata": {"title": "Streaming Test"},
                "style_guide": {"visual_aesthetic": "cinematic"},
                "shots": [
                    {
                        "shot_id": "shot_001",
                        "shot_type": "medium_shot",
                        "duration_seconds": 4.0,
                        "order_index": 0,
                    }
                ],
            }

        async def stream_text(self, *, delta: bool = False, debounce_by: float | None = 0.1):
            raise AssertionError("structured streaming should not use stream_text")

        async def get_output(self) -> MasterScript:
            return MasterScript(
                metadata=ProjectMetadata(title="Streaming Test"),
                style_guide=StyleGuide(visual_aesthetic="cinematic"),
                shots=[
                    ShotDefinition(
                        shot_id="shot_001",
                        shot_type=ShotType.medium_shot,
                        duration_seconds=4.0,
                        order_index=0,
                    )
                ],
            )

    class FakeRunStreamContext:
        async def __aenter__(self) -> FakeStreamedRunResult:
            return FakeStreamedRunResult()

        async def __aexit__(self, exc_type, exc, tb) -> None:
            _ = (exc_type, exc, tb)

    monkeypatch.setattr(agent.structure_agent, "run_stream", lambda _prompt: FakeRunStreamContext())

    captured_chunks: list[str] = []

    async def handle_chunk(chunk: str) -> None:
        captured_chunks.append(chunk)

    brief = CreativeBrief(
        title="Streaming Test",
        logline="A thief outruns the city before sunrise.",
        main_characters=[],
        setting="Mumbai at dawn",
        three_act_structure="Setup, chase, escape",
        visual_tone="cinematic",
        target_duration=60,
        technical_specs={},
    )

    result = _run(agent.generate_structure(brief, stream_handler=handle_chunk))

    assert result.metadata.title == "Streaming Test"
    assert len(captured_chunks) == 2
    assert "Streaming Test" in captured_chunks[0]
    assert "Shots: 1" in captured_chunks[-1]


def test_ideation_agent_generate_questions_streams_preview_snapshots_for_structured_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.agents.ideation import IdeationAgent
    from app.agents.schemas import ClarificationQuestion, IdeaDocument

    agent = IdeationAgent(
        model_name="test-model",
        base_url="https://example.test/v1",
        api_key="test",
    )

    question = ClarificationQuestion(
        question="What visual style should this project use?",
        dimension="style",
        priority=1,
        rationale="Style is still underspecified.",
        options=["Cinematic realism", "Stylized animation", "Graphic novel"],
    )

    class FakeStreamedRunResult:
        async def stream_output(self, *, debounce_by: float | None = 0.1):
            _ = debounce_by
            yield []
            yield [question]

        async def stream_text(self, *, delta: bool = False, debounce_by: float | None = 0.1):
            raise AssertionError("structured streaming should not use stream_text")

        async def get_output(self) -> list[ClarificationQuestion]:
            return [question]

    class FakeRunStreamContext:
        async def __aenter__(self) -> FakeStreamedRunResult:
            return FakeStreamedRunResult()

        async def __aexit__(self, exc_type, exc, tb) -> None:
            _ = (exc_type, exc, tb)

    monkeypatch.setattr(agent.question_agent, "run_stream", lambda _prompt: FakeRunStreamContext())

    captured_chunks: list[str] = []

    async def handle_chunk(chunk: str) -> None:
        captured_chunks.append(chunk)

    idea_doc = IdeaDocument(
        raw_idea="A courier outruns sunrise through Mumbai.",
        creative_summary="A fast-moving rooftop chase.",
        dimension_scores={
            "story": 0.8,
            "style": 0.3,
            "characters": 0.7,
            "technical": 0.7,
        },
        total_confidence=0.625,
    )

    result = _run(agent.generate_questions(idea_doc, stream_handler=handle_chunk))

    assert result == [question]
    assert captured_chunks[-1].startswith("1.")
    assert "visual style" in captured_chunks[-1].lower()


def test_qc_consistency_streaming_keeps_text_deltas_for_text_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.agents.qc import QCAgent

    agent = QCAgent(model_name="test-model", base_url="https://example.test/v1", api_key="test")

    class FakeStreamedRunResult:
        async def stream_text(self, *, delta: bool = False, debounce_by: float | None = 0.1):
            _ = debounce_by
            assert delta is True
            for chunk in ("0.", "84"):
                yield chunk

        async def get_output(self) -> str:
            return "0.84"

    class FakeRunStreamContext:
        async def __aenter__(self) -> FakeStreamedRunResult:
            return FakeStreamedRunResult()

        async def __aexit__(self, exc_type, exc, tb) -> None:
            _ = (exc_type, exc, tb)

    monkeypatch.setattr(
        agent.consistency_agent, "run_stream", lambda _prompt: FakeRunStreamContext()
    )

    captured_chunks: list[str] = []

    async def handle_chunk(chunk: str) -> None:
        captured_chunks.append(chunk)

    score = _run(
        agent.check_character_consistency(
            "https://example.test/reference.png",
            "https://example.test/generated.png",
            stream_handler=handle_chunk,
        )
    )

    assert score == 0.84
    assert captured_chunks == ["0.", "84"]


def test_persist_phase_outputs_links_generated_media_back_to_shots(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()

    class FakeAssetRepository:
        def __init__(self) -> None:
            self.rows: dict[str, dict[str, Any]] = {}

        async def get_by_project(self, project_id_value: UUID) -> list[dict[str, Any]]:
            return [row for row in self.rows.values() if row["project_id"] == str(project_id_value)]

        async def create_asset(self, **kwargs: Any) -> dict[str, Any]:
            asset_id = str(kwargs.get("asset_id") or uuid4())
            row = {
                "id": asset_id,
                "project_id": str(kwargs["project_id"]),
                "asset_type": kwargs["asset_type"],
                "file_url": kwargs.get("file_url"),
                "metadata": kwargs.get("metadata") or {},
                "status": kwargs.get("status", "pending"),
            }
            self.rows[asset_id] = row
            return row

        async def update_asset(self, asset_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
            row = self.rows[str(asset_id)]
            row.update(data)
            if "metadata" in data:
                row["metadata"] = data["metadata"]
            return row

    class FakeShotRepository:
        def __init__(self) -> None:
            self.rows: dict[str, dict[str, Any]] = {}

        async def get_by_shot_ref(self, shot_ref: str) -> dict[str, Any] | None:
            return self.rows.get(shot_ref)

        async def update_shot(self, shot_ref: str, data: dict[str, Any]) -> dict[str, Any]:
            self.rows[shot_ref].update(data)
            return self.rows[shot_ref]

        async def create(self, data: dict[str, Any]) -> dict[str, Any]:
            row = {"id": str(uuid4()), **data}
            self.rows[data["shot_id"]] = row
            return row

    fake_asset_repo = FakeAssetRepository()
    fake_shot_repo = FakeShotRepository()

    monkeypatch.setattr("app.db.get_asset_repository", lambda: fake_asset_repo)
    monkeypatch.setattr("app.db.get_shot_repository", lambda: fake_shot_repo)

    frame = {
        "id": "start_frame:shot_001",
        "shot_id": "shot_001",
        "type": "start_frame",
        "url": "projects/demo/start_frames/shot_001.png",
        "prompt": "Cinematic wide shot with heavy fog",
        "metadata": {
            "shot_type": "establishing_wide",
            "duration": 4.0,
            "generation_prompt": "Detailed compiled frame prompt",
        },
    }
    clip = {
        "id": "video_clip:shot_001",
        "shot_id": "shot_001",
        "type": "video_clip",
        "url": "projects/demo/video_clips/shot_001.mp4",
        "prompt": "Animate the fog drifting toward camera",
        "duration": 4.0,
        "metadata": {"shot_type": "establishing_wide"},
    }

    _run(orchestrator._persist_frames(project_id, [frame], Phase.FRAME_GENERATION))
    _run(orchestrator._persist_video_clips(project_id, [clip], Phase.VIDEO_GENERATION))

    stored_shot = fake_shot_repo.rows["shot_001"]
    assert stored_shot.get("start_frame_id"), "frame persistence must link start_frame_id"
    assert stored_shot.get("shot_prompt") == "Cinematic wide shot with heavy fog"
    assert stored_shot.get("frame_generation_prompt") == "Detailed compiled frame prompt"
    assert stored_shot.get("video_clip_id"), "video persistence must link video_clip_id"
    assert stored_shot.get("animation_prompt") == "Animate the fog drifting toward camera"


def test_export_all_includes_local_media_and_assembly_outputs(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))

    token = _signup_and_token(client, "export-all@example.com")
    project_id = _create_project(client, token, "Export Bundle")
    headers = {"Authorization": f"Bearer {token}"}

    project_repo = app.dependency_overrides[get_project_repository]()
    asset_repo = app.dependency_overrides[get_asset_repository]()
    shot_repo = app.dependency_overrides[get_shot_repository]()

    project_repo.rows[project_id]["creative_brief"] = {"title": "Export Bundle"}
    project_repo.rows[project_id]["master_script"] = {"shots": [{"shot_id": "shot_001"}]}

    start_frame_rel = f"projects/{project_id}/start_frames/shot_001.png"
    video_clip_rel = f"projects/{project_id}/video_clips/shot_001.mp4"
    assembled_rel = f"projects/{project_id}/exports/assembled_video.mp4"
    graded_rel = f"projects/{project_id}/exports/color_graded_video.mp4"
    final_rel = f"projects/{project_id}/exports/final_export.mp4"

    for relative_path, payload in (
        (start_frame_rel, b"png-bytes"),
        (video_clip_rel, b"\x00\x00\x00\x18ftypmp42video"),
        (assembled_rel, b"\x00\x00\x00\x18ftypmp42assembled"),
        (graded_rel, b"\x00\x00\x00\x18ftypmp42graded"),
        (final_rel, b"\x00\x00\x00\x18ftypmp42final"),
    ):
        target = tmp_path / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)

    start_frame_id = str(uuid4())
    video_clip_id = str(uuid4())
    asset_repo.rows[start_frame_id] = {
        "id": start_frame_id,
        "project_id": project_id,
        "asset_type": "start_frame",
        "file_url": start_frame_rel,
        "thumbnail_url": None,
        "generation_prompt": "Frame prompt",
        "full_generation_prompt": "Frame prompt",
        "quality_score": None,
        "qc_history": [],
        "metadata": {"shot_id": "shot_001", "prompt": "Frame prompt"},
        "status": "complete",
        "created_at": datetime.now(UTC).isoformat(),
        "updated_at": datetime.now(UTC).isoformat(),
    }
    asset_repo.rows[video_clip_id] = {
        "id": video_clip_id,
        "project_id": project_id,
        "asset_type": "video_clip",
        "file_url": video_clip_rel,
        "thumbnail_url": None,
        "generation_prompt": "Animation prompt",
        "full_generation_prompt": "Animation prompt",
        "quality_score": None,
        "qc_history": [],
        "metadata": {"shot_id": "shot_001"},
        "status": "complete",
        "created_at": datetime.now(UTC).isoformat(),
        "updated_at": datetime.now(UTC).isoformat(),
    }
    shot_repo.rows["shot_001"] = {
        "id": str(uuid4()),
        "project_id": project_id,
        "shot_id": "shot_001",
        "shot_type": "medium_shot",
        "duration_seconds": 4.0,
        "camera_movement": "push_in",
        "characters_present": [],
        "location_id": None,
        "action_description": "Hero enters frame",
        "status": "complete",
        "order_index": 0,
        "shot_prompt": "Shot prompt text",
        "frame_generation_prompt": "Frame prompt text",
        "animation_prompt": "Animation prompt text",
        "start_frame_id": start_frame_id,
        "video_clip_id": video_clip_id,
        "thumbnail_url": start_frame_rel,
        "file_url": video_clip_rel,
        "created_at": datetime.now(UTC).isoformat(),
        "updated_at": datetime.now(UTC).isoformat(),
    }

    orchestrator = get_pipeline_orchestrator()
    _run(
        orchestrator.update_context(
            UUID(project_id),
            {
                "assembled_video": {"storage_path": assembled_rel, "url": assembled_rel},
                "color_graded_video": {"storage_path": graded_rel, "url": graded_rel},
                "final_export": {"storage_path": final_rel, "url": final_rel},
            },
        )
    )

    response = client.post(f"/projects/{project_id}/export-all", headers=headers)
    assert response.status_code == 200, response.text

    archive = ZipFile(io.BytesIO(response.content))
    names = set(archive.namelist())
    manifest = json.loads(archive.read("export_manifest.json"))
    included_paths = {
        item["path"] for item in manifest["items"] if item.get("status") == "included"
    }

    assert "shots/shot_01/video.mp4" in names
    assert any(path.startswith("shots/shot_01/start_frame.") for path in names)
    assert "exports/assembled_video.mp4" in names
    assert "exports/color_graded_video.mp4" in names
    assert "exports/final_export.mp4" in names
    assert "exports/assembled_video.mp4" in included_paths
    assert "exports/final_export.mp4" in included_paths


def test_export_all_skips_unsafe_external_and_traversal_sources(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))

    token = _signup_and_token(client, "export-all-unsafe@example.com")
    project_id = _create_project(client, token, "Unsafe Export Bundle")
    headers = {"Authorization": f"Bearer {token}"}

    project_repo = app.dependency_overrides[get_project_repository]()
    asset_repo = app.dependency_overrides[get_asset_repository]()
    shot_repo = app.dependency_overrides[get_shot_repository]()

    project_repo.rows[project_id]["creative_brief"] = {"title": "Unsafe Export Bundle"}
    project_repo.rows[project_id]["master_script"] = {"shots": [{"shot_id": "shot_001"}]}

    asset_repo.rows[str(uuid4())] = {
        "id": str(uuid4()),
        "project_id": project_id,
        "asset_type": "start_frame",
        "file_url": "https://example.com/remote.png",
        "thumbnail_url": None,
        "generation_prompt": "Unsafe remote file",
        "full_generation_prompt": "Unsafe remote file",
        "quality_score": None,
        "qc_history": [],
        "metadata": {"shot_id": "shot_001"},
        "status": "complete",
        "created_at": datetime.now(UTC).isoformat(),
        "updated_at": datetime.now(UTC).isoformat(),
    }
    shot_repo.rows["shot_001"] = {
        "id": str(uuid4()),
        "project_id": project_id,
        "shot_id": "shot_001",
        "shot_type": "medium_shot",
        "duration_seconds": 4.0,
        "camera_movement": "push_in",
        "characters_present": [],
        "location_id": None,
        "action_description": "Unsafe shot",
        "status": "complete",
        "order_index": 0,
        "shot_prompt": "Shot prompt text",
        "frame_generation_prompt": "Frame prompt text",
        "animation_prompt": "Animation prompt text",
        "start_frame_id": None,
        "video_clip_id": None,
        "thumbnail_url": "../../etc/passwd",
        "file_url": "file:///etc/passwd",
        "created_at": datetime.now(UTC).isoformat(),
        "updated_at": datetime.now(UTC).isoformat(),
    }

    orchestrator = get_pipeline_orchestrator()
    _run(
        orchestrator.update_context(
            UUID(project_id),
            {
                "assembled_video": {
                    "storage_path": "https://example.com/final.mp4",
                    "url": "https://example.com/final.mp4",
                },
                "final_export": {
                    "storage_path": "../../outside.mp4",
                    "url": "../../outside.mp4",
                },
            },
        )
    )

    response = client.post(f"/projects/{project_id}/export-all", headers=headers)
    assert response.status_code == 200, response.text

    archive = ZipFile(io.BytesIO(response.content))
    names = set(archive.namelist())
    manifest = json.loads(archive.read("export_manifest.json"))
    blocked_items = [
        item for item in manifest["items"] if item.get("reason") == "unsafe_source_ref"
    ]

    assert "exports/final_export.mp4" not in names
    assert "exports/assembled_video.mp4" not in names
    assert "shots/shot_01/video.mp4" not in names
    assert blocked_items, manifest["items"]
