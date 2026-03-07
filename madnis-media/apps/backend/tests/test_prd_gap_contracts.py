from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

import app.db as db_module
from app.core.config import settings
from app.pipeline.bundle_store import ProductionBundleStore
from app.pipeline.orchestrator import (
    PipelineOrchestrator,
    PipelineStatus,
    get_pipeline_orchestrator,
)
from app.pipeline.phases import Phase
from app.services.media_pipeline_service import GeneratedMediaAsset, MediaPipelineService
from app.utils.websocket import ASSET_QC_RESULT, SHOT_FAILED
from tests.test_api_contracts import _create_project, _signup_and_token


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


def test_project_scoped_asset_upload_updates_pipeline_context(client: TestClient) -> None:
    token = _signup_and_token(client, "asset-sync@example.com")
    project_id = _create_project(client, token, "Asset Sync")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        f"/projects/{project_id}/assets/upload",
        headers=headers,
        data={"type": "style_frame"},
        files={"file": ("seed.png", b"seed-bytes", "image/png")},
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
        files={"file": ("replacement.png", b"replacement-bytes", "image/png")},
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


def test_save_status_updates_project_without_redundant_preflight_get(monkeypatch) -> None:
    class StubProjectRepository:
        def __init__(self) -> None:
            self.update_calls: list[tuple[UUID, dict[str, object]]] = []

        async def get(self, project_id: UUID) -> dict[str, object] | None:
            raise AssertionError("_save_status should not preflight with repo.get()")

        async def update(self, project_id: UUID, data: dict[str, object]) -> dict[str, object]:
            self.update_calls.append((project_id, data))
            return {"id": str(project_id), **data}

    repo = StubProjectRepository()
    monkeypatch.setattr(db_module, "get_project_repository", lambda: repo)

    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    status = PipelineStatus(current_phase=Phase.VIDEO_GENERATION, status="running")

    _run(orchestrator._save_status(project_id, status))

    assert len(repo.update_calls) == 1
    saved_project_id, saved_data = repo.update_calls[0]
    assert saved_project_id == project_id
    assert saved_data["status"] == "video_generation"
    assert saved_data["pipeline_status"]["current_phase"] == Phase.VIDEO_GENERATION.value


def test_persist_phase_outputs_saves_ideation_documents(monkeypatch) -> None:
    class StubProjectRepository:
        def __init__(self) -> None:
            self.idea_documents: list[tuple[UUID, dict[str, object]]] = []
            self.creative_briefs: list[tuple[UUID, dict[str, object]]] = []

        async def save_idea_document(
            self, project_id: UUID, idea_doc: dict[str, object]
        ) -> dict[str, object]:
            self.idea_documents.append((project_id, idea_doc))
            return {"id": str(project_id), "idea_document": idea_doc}

        async def save_creative_brief(
            self, project_id: UUID, brief: dict[str, object]
        ) -> dict[str, object]:
            self.creative_briefs.append((project_id, brief))
            return {"id": str(project_id), "creative_brief": brief}

    repo = StubProjectRepository()
    monkeypatch.setattr(db_module, "get_project_repository", lambda: repo)

    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    idea_document = {
        "raw_idea": "A courier outruns a collapsing city.",
        "clarifications": [],
        "creative_summary": "A neon chase through a collapsing skyline.",
        "dimension_scores": {"plot": 0.8, "characters": 0.9},
        "total_confidence": 0.85,
    }
    creative_brief = {
        "title": "Character Flow",
        "logline": "A courier outruns a collapsing city.",
        "main_characters": [
            {
                "character_id": "maya",
                "name": "Maya",
                "role": "protagonist",
                "description": "A determined bike courier with impossible timing.",
            }
        ],
        "setting": "A vertical megacity at dusk",
        "three_act_structure": "Act 1 setup, Act 2 chase, Act 3 escape",
        "visual_tone": "Neon kinetic thriller",
        "target_duration": 60,
        "technical_specs": {"aspect_ratio": "16:9"},
    }

    _run(
        orchestrator._persist_phase_outputs(
            project_id,
            Phase.IDEATION,
            {"idea_document": idea_document, "creative_brief": creative_brief},
        )
    )

    assert repo.idea_documents == [(project_id, idea_document)]
    assert repo.creative_briefs == [(project_id, creative_brief)]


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


def test_realtime_contract_event_names_are_stable() -> None:
    assert ASSET_QC_RESULT == "asset_qc_result"
    assert SHOT_FAILED == "shot_failed"
