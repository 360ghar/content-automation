from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.api.routes import pipeline as pipeline_routes
from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.phases import Phase, PhaseResult, PipelineScope, PipelineStage, PipelineStatus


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
