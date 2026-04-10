from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from uuid import uuid4

from app.core.config import settings
from app.core.startup_restore import restore_pipelines_from_bundle_store
from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.phases import Phase, PipelineStatus
from app.utils.request_context import clear_request_context, get_request_context


def test_startup_auto_resume_uses_admin_context_without_permission_errors(
    monkeypatch,
    caplog,
) -> None:
    """Verify restore_pipelines_from_bundle_store uses admin context directly."""
    project_id = uuid4()
    status = PipelineStatus(
        current_phase=Phase.SCRIPT_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    )
    orchestrator = PipelineOrchestrator()
    seen_contexts: dict[str, list[dict[str, object]]] = {"repo": [], "task": []}

    class FakeBundleStore:
        def list_all(self):
            return [
                {
                    "project_id": str(project_id),
                    "status": status.model_dump(mode="json"),
                }
            ]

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

    async def _run_restore():
        return await restore_pipelines_from_bundle_store(
            bundle_store=FakeBundleStore(),
            orchestrator=orchestrator,
            logger=logging.getLogger("test"),
        )

    with caplog.at_level(logging.INFO):
        count = asyncio.run(_run_restore())
        asyncio.run(asyncio.sleep(0))

    clear_request_context()

    assert count >= 1
    assert seen_contexts["repo"]
    assert seen_contexts["task"]
    assert all(context.get("use_admin") is True for context in seen_contexts["repo"])
    assert all(context.get("use_admin") is True for context in seen_contexts["task"])
    assert "permission denied for table projects" not in caplog.text


def test_startup_auto_resume_quarantines_orphan_bundles_without_restore_noise(
    monkeypatch,
    caplog,
) -> None:
    """Verify orphaned bundles are quarantined without error noise."""
    project_id = uuid4()
    quarantined: list[tuple[str, str]] = []
    orchestrator = PipelineOrchestrator()

    class FakeBundleStore:
        def list_all(self):
            return [
                {
                    "project_id": str(project_id),
                    "status": {
                        "status": "running",
                        "current_phase": "script_generation",
                    },
                }
            ]

        def quarantine(self, value, *, reason: str) -> None:
            quarantined.append((str(value), reason))

    async def fake_project_exists(_project_id) -> bool:
        return False

    monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "service-role-key")
    monkeypatch.setattr(orchestrator, "project_exists", fake_project_exists)

    async def _run_restore():
        return await restore_pipelines_from_bundle_store(
            bundle_store=FakeBundleStore(),
            orchestrator=orchestrator,
            logger=logging.getLogger("test"),
        )

    with caplog.at_level(logging.INFO):
        asyncio.run(_run_restore())

    assert quarantined == [(str(project_id), "orphaned_project")]
    assert "Failed to restore pipeline" not in caplog.text
