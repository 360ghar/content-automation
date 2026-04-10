from __future__ import annotations

import asyncio
import logging
import time
from copy import deepcopy
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from app.api import deps as deps_module
from app.main import should_log_handled_exception, should_log_request
from app.models import (
    CharacterDefinition,
    DialogueLine,
    MasterScript,
    MusicSpec,
    ProjectMetadata,
    SFXCue,
    ShotDefinition,
    ShotType,
    StyleGuide,
)
from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.phases import Phase, Phase6_AudioProduction, PhaseResult, PipelineStatus
from app.utils.logger import should_emit_repository_log
from app.utils.websocket import ConnectionManager


def _run(coro):
    return asyncio.run(coro)


def _contains_datetime(value):
    if isinstance(value, datetime):
        return True
    if isinstance(value, dict):
        return any(_contains_datetime(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_datetime(item) for item in value)
    return False


def _wire_status_store(
    monkeypatch: pytest.MonkeyPatch,
    orchestrator: PipelineOrchestrator,
    status: PipelineStatus,
) -> None:
    status_box = {"value": status}

    async def fake_load_status(_project_id):
        return status_box["value"]

    async def fake_save_status(_project_id, next_status: PipelineStatus) -> None:
        status_box["value"] = next_status

    async def _noop_async(*_args, **_kwargs) -> None:
        return None

    monkeypatch.setattr(orchestrator, "_load_status", fake_load_status)
    monkeypatch.setattr(orchestrator, "_save_status", fake_save_status)
    monkeypatch.setattr(orchestrator, "_save_bundle_snapshot", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(orchestrator, "_emit_pipeline", _noop_async)
    monkeypatch.setattr(orchestrator, "_emit_time_estimate", _noop_async)
    monkeypatch.setattr(orchestrator, "_emit_processing_log", _noop_async)
    monkeypatch.setattr(orchestrator, "_log_activity", _noop_async)
    monkeypatch.setattr(orchestrator, "_record_phase_audit", _noop_async)
    monkeypatch.setattr("app.pipeline.orchestrator.emit_stage_complete", _noop_async)
    monkeypatch.setattr("app.pipeline.orchestrator.emit_scope_reached", _noop_async)


def test_project_document_persistence_serializes_nested_datetimes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    captured: dict[str, dict] = {}

    class FakeProjectRepository:
        async def save_idea_document(self, project_id_value: UUID, payload: dict) -> None:
            _ = project_id_value
            captured["idea_document"] = payload

        async def save_creative_brief(self, project_id_value: UUID, payload: dict) -> None:
            _ = project_id_value
            captured["creative_brief"] = payload

        async def save_master_script(self, project_id_value: UUID, payload: dict) -> None:
            _ = project_id_value
            captured["master_script"] = payload

    monkeypatch.setattr("app.db.get_project_repository", lambda: FakeProjectRepository())

    master_script = MasterScript(
        metadata=ProjectMetadata(title="Serialization Contract"),
        style_guide=StyleGuide(),
        shots=[
            ShotDefinition(
                shot_id="shot_001",
                shot_type=ShotType.medium_shot,
                duration_seconds=4.0,
                order_index=0,
            )
        ],
    )

    payload = {
        "idea_document": {"created_at": datetime.now(UTC), "raw_idea": "Original seed"},
        "creative_brief": {"approved_at": datetime.now(UTC), "title": "Serialization Contract"},
        "master_script": master_script.model_dump(),
    }

    _run(orchestrator._persist_project_documents(project_id, payload))

    assert captured, "document persistence should still occur"
    assert _contains_datetime(captured) is False
    assert isinstance(captured["master_script"]["created_at"], str)
    assert captured["master_script"]["shots"][0]["shot_id"] == "shot_001"


def test_phase_audit_persistence_serializes_nested_datetimes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    captured: list[dict] = []

    class FakeAuditRepository:
        async def create_entry(self, payload: dict) -> dict:
            captured.append(payload)
            return payload

    async def fake_get_context(_project_id: UUID) -> dict:
        return {}

    async def fake_load_status(_project_id: UUID):
        return None

    monkeypatch.setattr("app.db.get_pipeline_audit_repository", lambda: FakeAuditRepository())
    monkeypatch.setattr(orchestrator, "get_context", fake_get_context)
    monkeypatch.setattr(orchestrator, "_load_status", fake_load_status)

    master_script = MasterScript(
        metadata=ProjectMetadata(title="Audit Serialization"),
        style_guide=StyleGuide(),
        shots=[
            ShotDefinition(
                shot_id="shot_001",
                shot_type=ShotType.medium_shot,
                duration_seconds=4.0,
                order_index=0,
            )
        ],
    )

    _run(
        orchestrator._record_phase_audit(
            project_id,
            phase=1,
            action="completed",
            phase_name="script_generation",
            inputs={"generated_at": datetime.now(UTC)},
            outputs={"master_script": master_script.model_dump()},
        )
    )

    assert captured, "audit persistence should still occur"
    assert _contains_datetime(captured[0]) is False
    assert isinstance(captured[0]["outputs"]["master_script"]["created_at"], str)


def test_pipeline_start_guard_prevents_side_effects_for_missing_project(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    side_effects: list[str] = []

    class FakeProjectRepository:
        async def get(self, project_id_value: UUID):
            _ = project_id_value
            return None

    async def fake_save_status(*_args, **_kwargs) -> None:
        side_effects.append("save_status")

    monkeypatch.setattr("app.db.get_project_repository", lambda: FakeProjectRepository())
    monkeypatch.setattr(orchestrator, "_save_status", fake_save_status)

    with pytest.raises(ValueError, match="Project not found"):
        _run(orchestrator.start_pipeline(project_id, {"initial_idea": "seed"}))

    assert side_effects == []
    assert project_id not in orchestrator._running_pipelines


def test_completed_pipeline_tasks_are_removed_from_running_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()

    class FakeProjectRepository:
        async def get(self, project_id_value: UUID):
            _ = project_id_value
            return {"id": str(project_id), "user_preferences": {}}

        async def get_by_id(self, project_id_value: UUID):
            return await self.get(project_id_value)

    async def _noop_async(*_args, **_kwargs) -> None:
        return None

    async def fake_run_pipeline(_project_id, _context, start_phase=None) -> None:
        _ = start_phase
        return None

    monkeypatch.setattr("app.db.get_project_repository", lambda: FakeProjectRepository())
    monkeypatch.setattr(orchestrator, "_save_status", _noop_async)
    monkeypatch.setattr(orchestrator, "_save_bundle_snapshot", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(orchestrator, "_emit_processing_log", _noop_async)
    monkeypatch.setattr(orchestrator, "_run_pipeline", fake_run_pipeline)

    async def scenario() -> None:
        await orchestrator.start_pipeline(project_id, {"initial_idea": "seed"})
        assert project_id in orchestrator._running_pipelines
        await asyncio.sleep(0)

    _run(scenario())

    assert project_id not in orchestrator._running_pipelines


def test_audio_production_runs_dialogue_music_and_sfx_in_parallel(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    from app.core.config import settings
    from app.services.media_pipeline_service import GeneratedMediaAsset

    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))
    monkeypatch.setattr(settings, "PIPELINE_AUDIO_CONCURRENCY", 6)

    phase = Phase6_AudioProduction()
    active_calls = 0
    max_active_calls = 0

    async def fake_dialogue(**_kwargs):
        nonlocal active_calls, max_active_calls
        active_calls += 1
        max_active_calls = max(max_active_calls, active_calls)
        await asyncio.sleep(0.05)
        active_calls -= 1
        return GeneratedMediaAsset(
            bytes_data=b"dialogue",
            extension="mp3",
            provider="test",
            metadata={},
        )

    async def fake_music(**_kwargs):
        nonlocal active_calls, max_active_calls
        active_calls += 1
        max_active_calls = max(max_active_calls, active_calls)
        await asyncio.sleep(0.05)
        active_calls -= 1
        return GeneratedMediaAsset(
            bytes_data=b"music",
            extension="mp3",
            provider="test",
            metadata={},
        )

    async def fake_sfx(**_kwargs):
        nonlocal active_calls, max_active_calls
        active_calls += 1
        max_active_calls = max(max_active_calls, active_calls)
        await asyncio.sleep(0.05)
        active_calls -= 1
        return GeneratedMediaAsset(
            bytes_data=b"sfx",
            extension="mp3",
            provider="test",
            metadata={},
        )

    monkeypatch.setattr(phase.media_service, "generate_dialogue", fake_dialogue)
    monkeypatch.setattr(phase.media_service, "generate_music", fake_music)
    monkeypatch.setattr(phase.media_service, "generate_sfx", fake_sfx)

    master_script = MasterScript(
        metadata=ProjectMetadata(title="Parallel Audio"),
        style_guide=StyleGuide(music_spec=MusicSpec(genre="ambient")),
        characters={
            "lead": CharacterDefinition(
                character_id="lead",
                name="Lead",
                role="protagonist",
            )
        },
        shots=[
            ShotDefinition(
                shot_id="shot_001",
                shot_type=ShotType.medium_shot,
                duration_seconds=4.0,
                order_index=0,
                dialogue=[
                    DialogueLine(
                        character_id="lead",
                        line="We move now.",
                        emotion="urgent",
                    ),
                    DialogueLine(
                        character_id="lead",
                        line="Stay close.",
                        emotion="focused",
                    ),
                ],
                sfx_cues=[
                    SFXCue(
                        description="Footsteps on wet pavement", timing_offset=0.1, duration=1.0
                    ),
                    SFXCue(description="Distant siren", timing_offset=1.5, duration=1.0),
                ],
            )
        ],
    )

    started_at = time.perf_counter()
    result = _run(
        phase.execute(
            uuid4(),
            {
                "video_clips": [{"shot_id": "shot_001", "url": "projects/demo/shot_001.mp4"}],
                "master_script": master_script.model_dump(mode="json"),
            },
        )
    )
    elapsed = time.perf_counter() - started_at

    assert result.success is True
    assert max_active_calls >= 3
    assert elapsed < 0.2


def test_audio_production_cancels_sibling_tasks_on_failure(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    from app.core.config import settings
    from app.services.media_pipeline_service import GeneratedMediaAsset

    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))
    phase = Phase6_AudioProduction()
    cancellations = {"music": False, "sfx": False}

    async def failing_dialogue(**_kwargs):
        await asyncio.sleep(0.01)
        raise RuntimeError("dialogue provider failed")

    async def slow_music(**_kwargs):
        try:
            await asyncio.sleep(0.2)
        except asyncio.CancelledError:
            cancellations["music"] = True
            raise
        return GeneratedMediaAsset(
            bytes_data=b"music", extension="mp3", provider="test", metadata={}
        )

    async def slow_sfx(**_kwargs):
        try:
            await asyncio.sleep(0.2)
        except asyncio.CancelledError:
            cancellations["sfx"] = True
            raise
        return GeneratedMediaAsset(bytes_data=b"sfx", extension="mp3", provider="test", metadata={})

    monkeypatch.setattr(phase.media_service, "generate_dialogue", failing_dialogue)
    monkeypatch.setattr(phase.media_service, "generate_music", slow_music)
    monkeypatch.setattr(phase.media_service, "generate_sfx", slow_sfx)

    master_script = MasterScript(
        metadata=ProjectMetadata(title="Audio Failure"),
        style_guide=StyleGuide(music_spec=MusicSpec(genre="ambient")),
        characters={
            "lead": CharacterDefinition(
                character_id="lead",
                name="Lead",
                role="protagonist",
            )
        },
        shots=[
            ShotDefinition(
                shot_id="shot_001",
                shot_type=ShotType.medium_shot,
                duration_seconds=4.0,
                order_index=0,
                dialogue=[DialogueLine(character_id="lead", line="Move.")],
                sfx_cues=[SFXCue(description="Alarm", timing_offset=0.0, duration=1.0)],
            )
        ],
    )

    result = _run(
        phase.execute(
            uuid4(),
            {
                "video_clips": [{"shot_id": "shot_001", "url": "projects/demo/shot_001.mp4"}],
                "master_script": master_script.model_dump(mode="json"),
            },
        )
    )

    assert result.success is False
    assert cancellations == {"music": True, "sfx": True}


def test_runtime_progress_updates_remain_monotonic_under_parallel_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.pipeline.phases import Phase, PipelineStatus

    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    stored_status = PipelineStatus(
        current_phase=Phase.ASSET_GENERATION,
        phase_progress=0.1,
        overall_progress=0.1,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    )

    async def fake_load_status(_project_id: UUID) -> PipelineStatus:
        return deepcopy(stored_status)

    async def fake_save_status(_project_id: UUID, next_status: PipelineStatus) -> None:
        if next_status.phase_progress < 0.5:
            await asyncio.sleep(0.05)
        stored_status.phase_progress = next_status.phase_progress
        stored_status.overall_progress = next_status.overall_progress

    async def fake_emit_pipeline(*_args, **_kwargs) -> None:
        return None

    monkeypatch.setattr(orchestrator, "_load_status", fake_load_status)
    monkeypatch.setattr(orchestrator, "_save_status", fake_save_status)
    monkeypatch.setattr(orchestrator, "_emit_pipeline", fake_emit_pipeline)

    async def run_updates() -> None:
        await asyncio.gather(
            orchestrator._update_runtime_progress(project_id, Phase.ASSET_GENERATION, 1, 4),
            orchestrator._update_runtime_progress(project_id, Phase.ASSET_GENERATION, 4, 4),
        )

    _run(run_updates())

    assert stored_status.phase_progress >= 0.95


def test_concise_logging_helpers_filter_expected_noise() -> None:
    assert should_emit_repository_log(logging.DEBUG, "concise") is False
    assert should_emit_repository_log(logging.INFO, "concise") is False
    assert should_emit_repository_log(logging.ERROR, "concise") is True

    assert should_log_request("GET", "/projects/123/pipeline/status", 401, 75.0) is False
    assert should_log_request("POST", "/projects/123/pipeline/start", 200, 75.0) is False
    assert should_log_request("GET", "/projects/123/assets", 200, 2500.0) is True

    assert should_log_handled_exception(401, "AUTH_INVALID_TOKEN") is False
    assert should_log_handled_exception(409, "AUTH_USER_ALREADY_EXISTS") is False
    assert should_log_handled_exception(500, "INTERNAL_ERROR") is True


def test_auth_dependency_logs_expected_missing_credentials_at_debug() -> None:
    level = deps_module._auth_failure_log_level("AUTH_INVALID_TOKEN")
    assert level == logging.DEBUG


def test_websocket_buffer_logging_is_deduplicated() -> None:
    manager = ConnectionManager()

    first = manager._should_log_buffer_miss("project-1", "pipeline_progress")
    second = manager._should_log_buffer_miss("project-1", "pipeline_progress")
    different = manager._should_log_buffer_miss("project-1", "asset_generated")

    assert first is True
    assert second is False
    assert different is True


def test_websocket_buffer_prunes_stale_projects_without_connections() -> None:
    manager = ConnectionManager()
    manager._buffer_retention_seconds = 10.0

    manager._buffer_event("stale-project", {"type": "pipeline_progress"})
    manager._buffer_event("active-project", {"type": "pipeline_progress"})
    manager._event_buffer_updated_at["stale-project"] = 0.0
    manager._event_buffer_updated_at["active-project"] = 0.0
    manager.active_connections["active-project"] = [object()]  # type: ignore[list-item]

    manager._prune_stale_buffers(now_timestamp=11.0)

    assert "stale-project" not in manager._event_buffer
    assert "active-project" in manager._event_buffer


def test_websocket_buffer_replay_does_not_clear_shared_project_history() -> None:
    manager = ConnectionManager()
    event = {"type": "pipeline_progress", "payload": {"progress": 42}}

    manager._buffer_event("project-1", event)

    first = manager.get_buffer("project-1")
    second = manager.get_buffer("project-1")

    assert first == [event]
    assert second == [event]


def test_websocket_buffer_replay_can_resume_from_last_seen_event_id() -> None:
    manager = ConnectionManager()

    manager._buffer_event("project-1", {"type": "pipeline_progress", "payload": {"progress": 25}})
    manager._buffer_event("project-1", {"type": "pipeline_progress", "payload": {"progress": 50}})

    replay = manager.get_buffer("project-1", last_event_id=1)

    assert len(replay) == 1
    assert replay[0]["payload"]["progress"] == 50
    assert replay[0]["event_id"] == 2


def test_completed_pipeline_clears_cached_context_and_flags(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.ASSEMBLY_EXPORT,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    )
    _wire_status_store(monkeypatch, orchestrator, status)

    async def _noop_async(*_args, **_kwargs) -> None:
        return None

    class SuccessfulHandler:
        async def execute(self, _project_id, _context):
            return PhaseResult(
                success=True,
                phase=Phase.ASSEMBLY_EXPORT,
                next_phase=None,
            )

        async def validate_input(self, _project_id) -> bool:
            return True

        def get_estimated_time(self, _project_id) -> int:
            return 0

    monkeypatch.setattr(
        "app.pipeline.orchestrator.get_phase_handler",
        lambda phase: SuccessfulHandler(),
    )
    monkeypatch.setattr(orchestrator, "_persist_project_documents", _noop_async)
    monkeypatch.setattr(orchestrator, "_persist_phase_outputs", _noop_async)
    monkeypatch.setattr(orchestrator, "_emit_generated_asset_events", _noop_async)
    monkeypatch.setattr(orchestrator, "_emit_video_clip_events", _noop_async)
    monkeypatch.setattr(orchestrator, "_emit_failed_shot_events", _noop_async)
    monkeypatch.setattr(orchestrator, "_emit_cost_update", _noop_async)

    orchestrator._context_store[project_id] = {"seed": "value"}

    _run(
        orchestrator._run_pipeline(
            project_id,
            {"pipeline_scope": status.scope.model_dump(mode="json")},
            Phase.ASSEMBLY_EXPORT,
        )
    )

    assert status.status == "completed"
    assert project_id not in orchestrator._context_store
    assert project_id not in orchestrator._paused
    assert project_id not in orchestrator._cancelled
