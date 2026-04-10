from __future__ import annotations

import asyncio
import logging
from uuid import uuid4

from app.core.exceptions import RepositoryError
from app.core.startup_restore import (
    mark_paused_pipeline,
    restore_pipelines_from_bundle_store,
)


class _OrchestratorWithPublicPause:
    def __init__(self) -> None:
        self.paused: list[str] = []

    def mark_paused(self, project_id) -> None:
        self.paused.append(str(project_id))


class _OrchestratorWithPausedSet:
    def __init__(self) -> None:
        self._paused = set()


def test_mark_paused_pipeline_prefers_public_mark_paused() -> None:
    project_id = uuid4()
    orchestrator = _OrchestratorWithPublicPause()

    mark_paused_pipeline(orchestrator, project_id)

    assert orchestrator.paused == [str(project_id)]


def test_mark_paused_pipeline_falls_back_to_private_paused_set() -> None:
    project_id = uuid4()
    orchestrator = _OrchestratorWithPausedSet()

    mark_paused_pipeline(orchestrator, project_id)

    assert project_id in orchestrator._paused


def test_restore_pipelines_resumes_running_and_pauses_paused() -> None:
    running_project_id = uuid4()
    paused_project_id = uuid4()
    resumed: list[str] = []
    paused: list[str] = []

    class FakeOrchestrator:
        async def project_exists(self, _project_id) -> bool:
            return True

        async def resume_pipeline(self, project_id) -> None:
            resumed.append(str(project_id))

        def mark_paused(self, project_id) -> None:
            paused.append(str(project_id))

    class FakeBundleStore:
        def list_all(self):
            return [
                {"project_id": str(running_project_id), "status": {"status": "running"}},
                {"project_id": str(paused_project_id), "status": {"status": "paused"}},
            ]

    restored = asyncio.run(
        restore_pipelines_from_bundle_store(
            bundle_store=FakeBundleStore(),
            orchestrator=FakeOrchestrator(),
            logger=logging.getLogger(__name__),
        )
    )

    assert restored == 2
    assert resumed == [str(running_project_id)]
    assert paused == [str(paused_project_id)]


def test_restore_skips_bundle_on_repository_error_without_quarantine() -> None:
    """When DB is unreachable (RepositoryError), bundles must NOT be quarantined."""
    project_id = uuid4()
    quarantined: list[tuple[str, str]] = []

    class FakeOrchestrator:
        async def project_exists(self, _project_id) -> bool:
            return True

        async def resume_pipeline(self, _project_id) -> None:
            raise RepositoryError(
                message="JSON could not be generated",
                operation="get_by_id",
                table="projects",
            )

    class FakeBundleStore:
        def list_all(self):
            return [
                {"project_id": str(project_id), "status": {"status": "running"}},
            ]

        def quarantine(self, value, *, reason: str) -> None:
            quarantined.append((str(value), reason))

    restored = asyncio.run(
        restore_pipelines_from_bundle_store(
            bundle_store=FakeBundleStore(),
            orchestrator=FakeOrchestrator(),
            logger=logging.getLogger(__name__),
        )
    )

    assert restored == 0
    assert quarantined == [], "Bundle must NOT be quarantined on transient DB error"


def test_restore_quarantines_bundle_on_genuine_missing_state() -> None:
    """When pipeline state genuinely doesn't exist, quarantine is correct."""
    project_id = uuid4()
    quarantined: list[tuple[str, str]] = []

    class FakeOrchestrator:
        async def project_exists(self, _project_id) -> bool:
            return True

        async def resume_pipeline(self, _project_id) -> None:
            raise ValueError(f"No pipeline state found for project {_project_id}")

    class FakeBundleStore:
        def list_all(self):
            return [
                {"project_id": str(project_id), "status": {"status": "running"}},
            ]

        def quarantine(self, value, *, reason: str) -> None:
            quarantined.append((str(value), reason))

    restored = asyncio.run(
        restore_pipelines_from_bundle_store(
            bundle_store=FakeBundleStore(),
            orchestrator=FakeOrchestrator(),
            logger=logging.getLogger(__name__),
        )
    )

    assert restored == 0
    assert quarantined == [(str(project_id), "missing_pipeline_state")]
