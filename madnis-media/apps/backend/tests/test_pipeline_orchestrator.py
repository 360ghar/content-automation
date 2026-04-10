from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.api.routes import pipeline as pipeline_routes
from app.core.config import settings
from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.phases import Phase, PhaseResult, PipelineScope, PipelineStage, PipelineStatus
from app.utils.request_context import (
    clear_request_context,
    get_request_context,
    set_request_context,
)


def _run(coro):
    return asyncio.run(coro)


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


@pytest.mark.parametrize(
    ("target_stage", "expected_status"),
    [
        (PipelineStage.ASSEMBLY, "stage_complete"),
        (PipelineStage.SCRIPTS, "scope_reached"),
    ],
)
def test_run_pipeline_records_resume_phase_for_stage_boundaries(
    monkeypatch: pytest.MonkeyPatch,
    target_stage: PipelineStage,
    expected_status: str,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
        scope=PipelineScope(target_stage=target_stage),
    )
    _wire_status_store(monkeypatch, orchestrator, status)

    class SuccessfulHandler:
        async def execute(self, _project_id, _context):
            return PhaseResult(
                success=True,
                phase=Phase.SCRIPT_GENERATION,
                next_phase=Phase.ASSET_GENERATION,
            )

        async def validate_input(self, _project_id) -> bool:
            return True

        def get_estimated_time(self, _project_id) -> int:
            return 0

    monkeypatch.setattr(
        "app.pipeline.orchestrator.get_phase_handler",
        lambda phase: SuccessfulHandler(),
    )

    _run(
        orchestrator._run_pipeline(
            project_id,
            {"pipeline_scope": status.scope.model_dump(mode="json")},
            Phase.SCRIPT_GENERATION,
        )
    )

    assert status.status == expected_status
    assert status.current_phase == Phase.SCRIPT_GENERATION
    assert status.checkpoint_data["resume_phase"] == Phase.ASSET_GENERATION


@pytest.mark.parametrize("boundary_status", ["stage_complete", "scope_reached"])
def test_resume_pipeline_uses_recorded_boundary_resume_phase(
    monkeypatch: pytest.MonkeyPatch,
    boundary_status: str,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status=boundary_status,
        started_at=datetime.now(UTC).isoformat(),
        checkpoint_data={"resume_phase": Phase.ASSET_GENERATION},
    )
    _wire_status_store(monkeypatch, orchestrator, status)
    monkeypatch.setattr(
        orchestrator,
        "_load_bundle_context",
        lambda _project_id: {"seed": "context"},
    )

    captured: dict[str, Phase] = {}

    async def fake_run_pipeline(_project_id, _context, start_phase=Phase.IDEATION) -> None:
        captured["phase"] = start_phase

    monkeypatch.setattr(orchestrator, "_run_pipeline", fake_run_pipeline)

    async def scenario() -> None:
        await orchestrator.resume_pipeline(project_id)
        await asyncio.sleep(0)

    _run(scenario())

    assert status.status == "running"
    assert captured["phase"] == Phase.ASSET_GENERATION


def test_pipeline_status_payload_preserves_checkpoint_phase_state() -> None:
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.ASSET_GENERATION,
        phase_progress=0.5,
        overall_progress=0.25,
        status="checkpoint",
        started_at=datetime.now(UTC).isoformat(),
    )

    payload = pipeline_routes._status_payload(project_id, status, context={})

    assert payload["checkpoint_required"] == "asset_generation"
    assert payload["phases"]["asset_generation"]["status"] == "checkpoint"


def test_pipeline_status_payload_includes_persistence_health_fields() -> None:
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
        status_revision=7,
        last_persisted_at="2026-03-17T09:00:00+00:00",
        persistence_mode="service_role",
        degraded_reasons=["snapshot_recovered"],
        error_code="SCRIPT_VALIDATION_FAILED",
        error_message="Validation failed",
        last_error_code="SCRIPT_VALIDATION_FAILED",
        last_error_stage="master_script",
    )

    payload = pipeline_routes._status_payload(project_id, status, context={})

    assert payload["status_revision"] == 7
    assert payload["last_persisted_at"] == "2026-03-17T09:00:00+00:00"
    assert payload["persistence_mode"] == "service_role"
    assert payload["degraded_reasons"] == ["snapshot_recovered"]
    assert payload["last_error_code"] == "SCRIPT_VALIDATION_FAILED"
    assert payload["last_error_stage"] == "master_script"


def test_execute_with_retry_does_not_retry_non_checkpoint_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    orchestrator.retry_base_delay = 0
    orchestrator.retry_max_delay = 0
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    )
    _wire_status_store(monkeypatch, orchestrator, status)

    attempts = {"count": 0}

    class FailingHandler:
        async def execute(self, _project_id, _context):
            attempts["count"] += 1
            return PhaseResult(
                success=False,
                phase=Phase.SCRIPT_GENERATION,
                error="LLM rejected output",
                checkpoint_required=False,
            )

        async def validate_input(self, _project_id) -> bool:
            return True

        def get_estimated_time(self, _project_id) -> int:
            return 0

    result = _run(
        orchestrator._execute_with_retry(
            FailingHandler(),
            project_id,
            {},
            phase_name="script_generation",
        )
    )

    assert result.success is False
    assert attempts["count"] == 1


def test_execute_with_retry_returns_structured_timeout_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    orchestrator.max_retries = 0
    orchestrator.retry_base_delay = 0
    orchestrator.retry_max_delay = 0
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    )
    _wire_status_store(monkeypatch, orchestrator, status)

    class TimeoutHandler:
        async def execute(self, _project_id, _context):
            raise asyncio.TimeoutError

        async def validate_input(self, _project_id) -> bool:
            return True

        def get_estimated_time(self, _project_id) -> int:
            return 0

    result = _run(
        orchestrator._execute_with_retry(
            TimeoutHandler(),
            project_id,
            {},
            phase_name="script_generation",
        )
    )

    assert result.success is False
    assert result.error_code == "TIMEOUT"
    assert result.error_message == "script_generation timed out"
    assert result.failed_stage == "script_generation"


def test_run_pipeline_failed_checkpoint_is_not_auto_approved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
        scope=PipelineScope(require_approval=False),
    )
    _wire_status_store(monkeypatch, orchestrator, status)
    monkeypatch.setattr(settings, "PIPELINE_AUTO_APPROVE_CHECKPOINTS", True)

    class FailedCheckpointHandler:
        async def execute(self, _project_id, _context):
            return PhaseResult(
                success=False,
                phase=Phase.SCRIPT_GENERATION,
                error="Script validation failed",
                error_code="SCRIPT_VALIDATION_FAILED",
                error_message="Script validation failed",
                failed_stage="master_script",
                checkpoint_required=True,
            )

        async def validate_input(self, _project_id) -> bool:
            return True

        def get_estimated_time(self, _project_id) -> int:
            return 0

    monkeypatch.setattr(
        "app.pipeline.orchestrator.get_phase_handler",
        lambda phase: FailedCheckpointHandler(),
    )

    _run(
        orchestrator._run_pipeline(
            project_id,
            {"pipeline_scope": status.scope.model_dump(mode="json")},
            Phase.SCRIPT_GENERATION,
        )
    )

    assert status.status == "checkpoint"
    assert status.current_phase == Phase.SCRIPT_GENERATION
    assert status.checkpoint_data["error"] == "Script validation failed"
    assert status.checkpoint_data["failed_stage"] == "master_script"
    assert project_id in orchestrator._paused


def test_start_pipeline_requires_service_key_for_background_persistence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    clear_request_context()
    set_request_context({"access_token": "user-token"})
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "")
    monkeypatch.setattr(
        "app.db.get_project_repository",
        lambda: (_ for _ in ()).throw(AssertionError("project repo should not be used")),
    )

    try:
        with pytest.raises(RuntimeError, match="SUPABASE_SERVICE_KEY"):
            _run(orchestrator.start_pipeline(project_id, {"initial_idea": "seed"}))
    finally:
        clear_request_context()


def test_load_status_prefers_newer_bundle_revision_and_backfills_db(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    repo_updates: list[dict[str, object]] = []
    db_status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
        status_revision=2,
    )
    bundle_status = PipelineStatus(
        current_phase=Phase.ASSET_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
        status_revision=5,
        last_persisted_at="2026-03-17T11:30:00+00:00",
    )

    class FakeProjectRepository:
        async def get(self, _project_id):
            return {
                "id": str(project_id),
                "pipeline_status": db_status.model_dump(mode="json"),
            }

        async def update(self, _project_id, data):
            repo_updates.append(data)
            return {
                "id": str(project_id),
                "pipeline_status": data["pipeline_status"],
                "status": data["status"],
            }

    monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "service-role-key")
    monkeypatch.setattr("app.db.get_project_repository", lambda: FakeProjectRepository())
    monkeypatch.setattr(
        orchestrator,
        "_load_bundle_snapshot",
        lambda _project_id: {
            "revision": 5,
            "status": bundle_status.model_dump(mode="json"),
            "context": {"seed": "snapshot"},
        },
    )

    loaded = _run(orchestrator._load_status(project_id))

    assert loaded is not None
    assert loaded.current_phase == Phase.ASSET_GENERATION
    assert loaded.status_revision == 5
    assert repo_updates
    assert repo_updates[0]["pipeline_status"]["status_revision"] == 5


def test_resume_pipeline_without_request_token_uses_admin_request_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="checkpoint",
        started_at=datetime.now(UTC).isoformat(),
    )
    seen_contexts: dict[str, list[dict[str, object]]] = {"repo": [], "task": []}

    class FakeProjectRepository:
        async def get(self, _project_id):
            seen_contexts["repo"].append(get_request_context())
            return {
                "id": str(project_id),
                "pipeline_status": status.model_dump(mode="json"),
            }

        async def update(self, _project_id, data):
            seen_contexts["repo"].append(get_request_context())
            return {
                "id": str(project_id),
                "pipeline_status": data["pipeline_status"],
                "status": data["status"],
            }

    async def fake_run_pipeline(_project_id, _context, start_phase=Phase.IDEATION) -> None:
        _ = start_phase
        seen_contexts["task"].append(get_request_context())

    async def _noop_async(*_args, **_kwargs) -> None:
        return None

    clear_request_context()
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "service-role-key")
    monkeypatch.setattr("app.db.get_project_repository", lambda: FakeProjectRepository())
    monkeypatch.setattr(orchestrator, "_load_bundle_context", lambda _project_id: {"seed": "ctx"})
    monkeypatch.setattr(orchestrator, "_save_bundle_snapshot", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(orchestrator, "_emit_processing_log", _noop_async)
    monkeypatch.setattr(orchestrator, "_run_pipeline", fake_run_pipeline)

    async def scenario() -> None:
        await orchestrator.resume_pipeline(project_id)
        await asyncio.sleep(0)

    try:
        _run(scenario())
    finally:
        clear_request_context()

    assert seen_contexts["repo"]
    assert seen_contexts["task"]
    assert all(context.get("use_admin") is True for context in seen_contexts["repo"])
    assert all(context.get("use_admin") is True for context in seen_contexts["task"])
    assert all("access_token" not in context for context in seen_contexts["repo"])


def test_start_pipeline_without_request_token_uses_admin_request_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = PipelineOrchestrator()
    project_id = uuid4()
    seen_contexts: dict[str, list[dict[str, object]]] = {"repo": [], "task": []}

    class FakeProjectRepository:
        async def get_by_id(self, _project_id):
            seen_contexts["repo"].append(get_request_context())
            return {
                "id": str(project_id),
                "user_preferences": {"target_stage": "assembly"},
                "pipeline_status": {},
            }

        async def get(self, _project_id):
            seen_contexts["repo"].append(get_request_context())
            return {
                "id": str(project_id),
                "pipeline_status": {},
            }

        async def update(self, _project_id, data):
            seen_contexts["repo"].append(get_request_context())
            return {
                "id": str(project_id),
                "pipeline_status": data["pipeline_status"],
                "status": data["status"],
            }

    async def fake_run_pipeline(_project_id, _context, start_phase=Phase.IDEATION) -> None:
        _ = start_phase
        seen_contexts["task"].append(get_request_context())

    async def _noop_async(*_args, **_kwargs) -> None:
        return None

    clear_request_context()
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "service-role-key")
    monkeypatch.setattr("app.db.get_project_repository", lambda: FakeProjectRepository())
    monkeypatch.setattr(orchestrator, "_save_bundle_snapshot", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(orchestrator, "_emit_processing_log", _noop_async)
    monkeypatch.setattr(orchestrator, "_run_pipeline", fake_run_pipeline)

    async def scenario() -> None:
        await orchestrator.start_pipeline(project_id, {"initial_idea": "seed"})
        await asyncio.sleep(0)

    try:
        _run(scenario())
    finally:
        clear_request_context()

    assert seen_contexts["repo"]
    assert seen_contexts["task"]
    assert seen_contexts["repo"][0].get("use_admin") is True
    assert all(context.get("use_admin") is True for context in seen_contexts["task"])


def test_persistence_helpers_use_injected_gateway_and_keep_bundle_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    persisted: dict[str, list[dict[str, object]]] = {
        "prompt_versions": [],
        "generation_attempts": [],
        "pipeline_prompts": [],
    }

    class FakePersistenceGateway:
        async def create_prompt_version(self, data: dict[str, object]) -> None:
            persisted["prompt_versions"].append(data)

        async def create_generation_attempt(self, data: dict[str, object]) -> None:
            persisted["generation_attempts"].append(data)

        async def save_pipeline_prompt(self, **kwargs) -> None:
            persisted["pipeline_prompts"].append(kwargs)

    orchestrator = PipelineOrchestrator(persistence_gateway=FakePersistenceGateway())
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SHOT_PROMPT_BUILDING,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    )
    orchestrator._context_store[project_id] = {}

    async def fake_load_status(_project_id):
        return status

    monkeypatch.setattr(orchestrator, "_load_bundle_context", lambda _project_id: None)
    monkeypatch.setattr(orchestrator, "_load_status", fake_load_status)
    monkeypatch.setattr(orchestrator, "_save_bundle_snapshot", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        "app.db.get_prompt_version_repository",
        lambda: (_ for _ in ()).throw(AssertionError("prompt version repo should not be used")),
    )
    monkeypatch.setattr(
        "app.db.get_generation_attempt_repository",
        lambda: (_ for _ in ()).throw(AssertionError("generation attempt repo should not be used")),
    )
    monkeypatch.setattr(
        "app.db.get_pipeline_prompt_repository",
        lambda: (_ for _ in ()).throw(AssertionError("pipeline prompt repo should not be used")),
    )

    async def scenario() -> None:
        await orchestrator._record_prompt_version(
            project_id,
            prompt_id="shot_001",
            prompt_snapshot={"prompt": "A glowing crib under moonlight."},
            change_reason="initial_generation",
        )
        await orchestrator._record_generation_attempt(
            project_id,
            target_key="shot_001",
            shot_id="shot_001",
            status="completed",
            prompt_text="A glowing crib under moonlight.",
            full_prompt="A glowing crib under moonlight.",
            generation_params={"seed": 7},
            asset_payload={"url": "/video.mp4", "metadata": {"provider": "veo3"}},
        )
        await orchestrator._record_pipeline_prompt(
            project_id,
            phase="shot_prompt_building",
            prompt_type="shot",
            prompt_text="A glowing crib under moonlight.",
            entity_id="shot_001",
            entity_type="shot",
            metadata={"generation_params": {"seed": 7}},
        )

    _run(scenario())

    context = _run(orchestrator.get_context(project_id))

    assert persisted["prompt_versions"]
    assert persisted["generation_attempts"]
    assert persisted["pipeline_prompts"]
    assert "shot_001" in context["prompt_versions"]
    assert "shot_001" in context["generation_attempts"]
    assert context["pipeline_prompt_feed"][0]["prompt_type"] == "shot"
