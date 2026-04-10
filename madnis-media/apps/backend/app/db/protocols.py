"""Protocol interfaces for repository duck-typing.

These ``typing.Protocol`` definitions replace ``hasattr()`` checks scattered
across the pipeline orchestrator, services, and API routes.  Every concrete
repository in ``app.db.repository`` already satisfies the corresponding
protocol; the protocols simply make the contract explicit so that:

* Static type-checkers can verify call-sites at lint time.
* Test fakes can be validated with ``isinstance(fake, SomeProtocol)``.
* New implementations get a clear list of methods to fulfil.

All protocols are ``@runtime_checkable`` so ``isinstance`` works at runtime.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable
from uuid import UUID

# ---------------------------------------------------------------------------
# Project repository
# ---------------------------------------------------------------------------


@runtime_checkable
class ProjectRepo(Protocol):
    """Minimal project-repository surface used by the pipeline layer."""

    async def get(self, id: UUID) -> dict[str, Any] | None: ...

    async def get_by_id(self, id: UUID) -> dict[str, Any] | None: ...

    async def update(self, id: UUID, data: dict[str, Any]) -> dict[str, Any]: ...

    async def save_idea_document(
        self, project_id: UUID, idea_doc: dict[str, Any]
    ) -> dict[str, Any]: ...

    async def save_creative_brief(
        self, project_id: UUID, brief: dict[str, Any]
    ) -> dict[str, Any]: ...

    async def save_master_script(
        self, project_id: UUID, script: dict[str, Any]
    ) -> dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Asset repository
# ---------------------------------------------------------------------------


@runtime_checkable
class AssetRepo(Protocol):
    """Asset-repository surface used by the pipeline orchestrator."""

    async def create_asset(
        self,
        project_id: UUID,
        asset_type: str,
        file_url: str | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]: ...

    async def update_asset(self, asset_id: UUID, data: dict[str, Any]) -> dict[str, Any]: ...

    async def get_by_source_id(self, project_id: UUID, source_id: str) -> dict[str, Any] | None: ...

    async def get_by_project(
        self, project_id: UUID, asset_type: str | None = None
    ) -> list[dict[str, Any]]: ...


# ---------------------------------------------------------------------------
# Shot repository
# ---------------------------------------------------------------------------


@runtime_checkable
class ShotRepo(Protocol):
    """Shot-repository surface used by the pipeline orchestrator."""

    async def create(self, data: dict[str, Any]) -> dict[str, Any]: ...

    async def get_by_shot_ref(self, shot_ref: str) -> dict[str, Any] | None: ...

    async def update_shot(self, shot_ref: str, data: dict[str, Any]) -> dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Export repository
# ---------------------------------------------------------------------------


@runtime_checkable
class ExportRepo(Protocol):
    """Export-repository surface used by the pipeline and export routes."""

    async def create_export(
        self,
        project_id: UUID,
        format: str,
        resolution: str,
    ) -> dict[str, Any]: ...

    async def update(self, id: UUID, data: dict[str, Any]) -> dict[str, Any]: ...

    async def get_by_project(self, project_id: UUID, limit: int = 20) -> list[dict[str, Any]]: ...


# ---------------------------------------------------------------------------
# Pipeline prompt repository
# ---------------------------------------------------------------------------


@runtime_checkable
class PipelinePromptRepo(Protocol):
    """Pipeline-prompt repository surface used by the orchestrator."""

    async def save_prompt(
        self,
        project_id: UUID,
        phase: str,
        prompt_type: str,
        prompt_text: str,
        entity_id: str | None = None,
        entity_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...

    async def get_by_project(
        self,
        project_id: UUID,
        phase: str | None = None,
        prompt_type: str | None = None,
    ) -> list[dict[str, Any]]: ...


# ---------------------------------------------------------------------------
# Prompt version repository
# ---------------------------------------------------------------------------


@runtime_checkable
class PromptVersionRepo(Protocol):
    """Prompt-version repository surface used by the orchestrator."""

    async def create_version(self, data: dict[str, Any]) -> dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Generation attempt repository
# ---------------------------------------------------------------------------


@runtime_checkable
class GenerationAttemptRepo(Protocol):
    """Generation-attempt repository surface used by the orchestrator."""

    async def create_attempt(self, data: dict[str, Any]) -> dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Pipeline audit repository
# ---------------------------------------------------------------------------


@runtime_checkable
class PipelineAuditRepo(Protocol):
    """Pipeline-audit repository surface used by the orchestrator."""

    async def create_entry(self, data: dict[str, Any]) -> dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Activity log repository
# ---------------------------------------------------------------------------


@runtime_checkable
class ActivityLogRepo(Protocol):
    """Activity-log repository surface used by the orchestrator."""

    async def log(
        self,
        project_id: UUID,
        event_type: str,
        category: str,
        message: str,
        details: dict[str, Any] | None = None,
        user_id: UUID | None = None,
    ) -> dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Bundle store (not a DB repository, but duck-typed in startup_restore)
# ---------------------------------------------------------------------------


@runtime_checkable
class BundleStoreWithQuarantine(Protocol):
    """Bundle store that supports quarantining stale snapshots."""

    def quarantine(self, project_id: UUID, *, reason: str) -> Any: ...
