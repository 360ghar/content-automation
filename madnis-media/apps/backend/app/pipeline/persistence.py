"""Database I/O helpers extracted from PipelineOrchestrator.

``PipelinePersistence`` encapsulates all direct database interactions so that
the orchestrator can focus on phase-execution logic.  Repository references
are resolved lazily (via ``app.db`` module-level getters) to avoid circular
imports and to honour the request-scoped Supabase client configuration.

NOTE: This module deliberately avoids top-level imports of
``app.pipeline.phases`` and ``app.models`` to prevent a circular import chain
(script -> pipeline -> phases -> agents -> script).  All such references are
resolved at call time inside method bodies.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any
from uuid import UUID

if TYPE_CHECKING:
    from app.db.protocols import AssetRepo

logger = logging.getLogger(__name__)


def _coerce_uuid(value: Any) -> UUID | None:
    """Best-effort coercion of *value* to a :class:`~uuid.UUID`."""
    try:
        return UUID(str(value))
    except Exception:
        return None


class PipelinePersistence:
    """Thin layer around repository calls used by the pipeline orchestrator.

    Constructor arguments
    ---------------------
    prepare_request_context:
        Callable that ensures the request context is set up for privileged
        database access (mirrors ``PipelineOrchestrator._prepare_pipeline_request_context``).
    persistence_mode_fn:
        Callable that returns the current persistence mode string
        (mirrors ``PipelineOrchestrator._persistence_mode``).
    """

    def __init__(
        self,
        *,
        prepare_request_context: Any = None,
        persistence_mode_fn: Any = None,
    ) -> None:
        self._prepare_request_context = prepare_request_context
        self._persistence_mode_fn = persistence_mode_fn

    # ------------------------------------------------------------------
    # Status persistence
    # ------------------------------------------------------------------

    async def save_status(
        self,
        project_id: UUID,
        status: Any,
        *,
        prefer_admin: bool = True,
    ) -> None:
        """Persist *status* into the project's ``pipeline_status`` JSONB column."""
        if self._prepare_request_context is None:
            logger.warning(
                "Pipeline status not saved: no request context configured",
                extra={"project_id": str(project_id)},
            )
            return
        request_ctx = self._prepare_request_context(force_admin=prefer_admin)
        if request_ctx.get("pipeline_auth_unavailable") is True:
            logger.warning(
                "Pipeline status not saved: auth unavailable",
                extra={"project_id": str(project_id), "status": getattr(status, "status", None)},
            )
            return
        for attempt in range(2):
            try:
                from app.db import get_project_repository

                repo = get_project_repository()
                project = await repo.get(project_id)
                if project:
                    update_data = {
                        "pipeline_status": status.model_dump(mode="json"),
                        "status": self.map_phase_to_status(status.current_phase, status.status),
                    }
                    await repo.update(project_id, update_data)
                return
            except Exception:
                if attempt == 0:
                    await asyncio.sleep(0.5)
                    continue
                if "status_save_failed" not in status.degraded_reasons:
                    status.degraded_reasons.append("status_save_failed")
                logger.exception(
                    "Failed to save pipeline status",
                    extra={"project_id": str(project_id), "status": status.status},
                )

    async def load_status(
        self,
        project_id: UUID,
        *,
        prefer_admin: bool = True,
        load_bundle_snapshot_fn: Any = None,
    ) -> Any:
        """Load the pipeline status, reconciling DB and bundle-snapshot revisions."""
        from app.core.exceptions import RepositoryError
        from app.pipeline.phases import PipelineStatus as _PipelineStatus

        if self._prepare_request_context is None:
            return None
        request_ctx = self._prepare_request_context(force_admin=prefer_admin)
        if request_ctx.get("pipeline_auth_unavailable") is True:
            return None
        try:
            from app.db import get_project_repository

            repo = get_project_repository()
            project = await repo.get(project_id)
            db_status = (
                _PipelineStatus(**project["pipeline_status"])
                if project and project.get("pipeline_status")
                else None
            )
            snapshot = load_bundle_snapshot_fn(project_id) if load_bundle_snapshot_fn else None
            snapshot_status = (
                _PipelineStatus(**snapshot["status"])
                if snapshot and isinstance(snapshot.get("status"), dict)
                else None
            )
            if snapshot_status and (
                db_status is None
                or int(snapshot_status.status_revision or 0) > int(db_status.status_revision or 0)
            ):
                if (
                    db_status is None
                    or snapshot_status.status_revision != db_status.status_revision
                ):
                    await repo.update(
                        project_id,
                        {
                            "pipeline_status": snapshot_status.model_dump(mode="json"),
                            "status": self.map_phase_to_status(
                                snapshot_status.current_phase,
                                snapshot_status.status,
                            ),
                        },
                    )
                return snapshot_status
            return db_status
        except RepositoryError:
            raise
        except Exception:
            logger.warning(
                "Failed to load pipeline status",
                extra={"project_id": str(project_id)},
                exc_info=True,
            )
        return None

    # ------------------------------------------------------------------
    # Asset persistence
    # ------------------------------------------------------------------

    async def upsert_asset(
        self,
        asset_repo: AssetRepo,
        project_id: UUID,
        entry: dict[str, Any],
        status: str,
    ) -> dict[str, Any] | None:
        """Create or update an asset row for a pipeline-generated artefact."""
        metadata = dict(entry.get("metadata") or {})
        source_id = str(entry.get("id") or entry.get("shot_id") or "")
        if source_id:
            metadata.setdefault("source_id", source_id)
        if entry.get("prompt"):
            metadata.setdefault("prompt", entry.get("prompt"))
        if entry.get("file_size") is not None:
            metadata["file_size"] = entry.get("file_size")
        if entry.get("storage_path") is not None:
            metadata["storage_path"] = entry.get("storage_path")

        generation_prompt = str(metadata.get("prompt") or entry.get("prompt") or "") or None
        full_generation_prompt = (
            str(metadata.get("generation_prompt") or generation_prompt or "") or None
        )
        quality_score = metadata.get("qc_score")
        qc_history = metadata.get("qc_history") or []
        if metadata.get("qc_enabled") and quality_score is not None:
            qc_history = [
                {
                    "iteration": 1,
                    "score": quality_score,
                    "issues": metadata.get("qc_issues") or [],
                    "suggestions": metadata.get("qc_suggestions") or [],
                    "passed": metadata.get("qc_passed", True),
                }
            ]

        existing_id: UUID | None = None
        if source_id:
            try:
                existing = await asset_repo.get_by_source_id(project_id, source_id)
                if existing:
                    existing_id = _coerce_uuid(existing.get("id"))
            except Exception:
                logger.debug("get_by_source_id lookup failed, will create new asset")

        payload = {
            "status": status,
            "file_url": entry.get("url"),
            "metadata": metadata,
            "generation_prompt": generation_prompt,
            "full_generation_prompt": full_generation_prompt,
            "quality_score": quality_score,
            "qc_history": qc_history,
        }
        for relation_key in ("shot_id", "character_id", "location_id"):
            if entry.get(relation_key) is not None:
                payload[relation_key] = entry.get(relation_key)

        if existing_id:
            return await asset_repo.update_asset(existing_id, payload)

        create_kwargs = {
            "project_id": project_id,
            "asset_type": entry.get("type") or "image",
            "file_url": entry.get("url"),
            "metadata": metadata,
            "status": status,
            "generation_prompt": generation_prompt,
            "full_generation_prompt": full_generation_prompt,
            "quality_score": quality_score,
            "qc_history": qc_history,
        }
        if source_id:
            create_kwargs["asset_id"] = source_id
        for relation_key in ("shot_id", "character_id", "location_id"):
            if entry.get(relation_key) is not None:
                create_kwargs[relation_key] = entry.get(relation_key)

        return await asset_repo.create_asset(**create_kwargs)

    # ------------------------------------------------------------------
    # Shot persistence
    # ------------------------------------------------------------------

    async def upsert_shot(
        self,
        project_id: UUID,
        shot_id: str,
        shot_type: str | None,
        duration: float,
        status: str,
        order_index: int,
        action_description: str | None = None,
        shot_prompt: str | None = None,
        frame_generation_prompt: str | None = None,
        animation_prompt: str | None = None,
        start_frame_id: str | None = None,
        video_clip_id: str | None = None,
        file_url: str | None = None,
        thumbnail_url: str | None = None,
    ) -> None:
        """Create or update a shot row."""
        if not shot_id:
            return

        from app.db import get_shot_repository

        shot_repo = get_shot_repository()
        payload: dict[str, Any] = {
            "duration_seconds": duration if duration > 0 else 4.0,
            "status": status,
            "order_index": order_index,
        }
        if action_description is not None:
            payload["action_description"] = action_description
        if shot_prompt is not None:
            payload["shot_prompt"] = shot_prompt
        if frame_generation_prompt is not None:
            payload["frame_generation_prompt"] = frame_generation_prompt
        if animation_prompt is not None:
            payload["animation_prompt"] = animation_prompt
        if start_frame_id is not None:
            payload["start_frame_id"] = start_frame_id
        if video_clip_id is not None:
            payload["video_clip_id"] = video_clip_id
        if file_url is not None:
            payload["file_url"] = file_url
        if thumbnail_url is not None:
            payload["thumbnail_url"] = thumbnail_url

        existing = await shot_repo.get_by_shot_ref(shot_id)

        if existing:
            await shot_repo.update_shot(shot_id, payload)
            return

        await shot_repo.create(
            {
                "project_id": str(project_id),
                "shot_id": shot_id,
                "shot_type": shot_type or "medium_shot",
                "duration_seconds": payload["duration_seconds"],
                "status": status,
                "order_index": order_index,
                "action_description": action_description,
                "shot_prompt": shot_prompt,
                "frame_generation_prompt": frame_generation_prompt,
                "animation_prompt": animation_prompt,
                "start_frame_id": start_frame_id,
                "video_clip_id": video_clip_id,
                "metadata": {
                    **({"file_url": file_url} if file_url else {}),
                    **({"thumbnail_url": thumbnail_url} if thumbnail_url else {}),
                },
                "camera_movement": "static",
                "characters_present": [],
                "props_present": [],
                "dialogue": [],
                "generation_strategy": {},
                "continuity_notes": "",
                "sfx_cues": [],
            }
        )

    # ------------------------------------------------------------------
    # Export persistence
    # ------------------------------------------------------------------

    async def persist_export(self, project_id: UUID, export_data: dict[str, Any]) -> None:
        """Upsert the final-export record."""
        from app.db import get_export_repository

        export_repo = get_export_repository()
        target_payload: dict[str, Any] = {
            "status": "complete",
            "progress": 1.0,
            "output_url": export_data.get("url"),
            "error_message": None,
            "format": export_data.get("format") or "mp4",
            "resolution": export_data.get("resolution") or "1080p",
        }

        existing = await export_repo.get_by_project(project_id, limit=1)
        if existing:
            export_id = _coerce_uuid(existing[0].get("id"))
            if export_id is not None:
                await export_repo.update(export_id, target_payload)
                return

        export_format = str(target_payload["format"])
        export_resolution = str(target_payload["resolution"])
        created = await export_repo.create_export(
            project_id=project_id,
            format=export_format,
            resolution=export_resolution,
        )
        created_id = _coerce_uuid(created.get("id"))
        if created_id is not None:
            await export_repo.update(created_id, target_payload)

    # ------------------------------------------------------------------
    # Project document persistence
    # ------------------------------------------------------------------

    async def persist_project_documents(
        self,
        project_id: UUID,
        data: dict[str, Any],
        *,
        json_safe_fn: Any = None,
    ) -> None:
        """Persist idea document, creative brief, or master script to the project row."""
        if not data:
            return
        try:
            from app.db import get_project_repository

            repo = get_project_repository()
            safe_data = json_safe_fn(data) if json_safe_fn else data
            if safe_data.get("idea_document"):
                await repo.save_idea_document(project_id, safe_data["idea_document"])
            if safe_data.get("creative_brief"):
                await repo.save_creative_brief(project_id, safe_data["creative_brief"])
            if safe_data.get("master_script"):
                await repo.save_master_script(project_id, safe_data["master_script"])
        except Exception:
            logger.warning(
                "Failed to persist project documents -- pipeline will continue in degraded mode",
                extra={"project_id": str(project_id), "keys": sorted(data.keys())},
                exc_info=True,
            )
            raise

    # ------------------------------------------------------------------
    # Activity / audit logging
    # ------------------------------------------------------------------

    async def log_activity(
        self,
        project_id: UUID,
        event_type: str,
        category: str,
        message: str,
        details: dict[str, Any],
    ) -> None:
        """Write a row to the activity_log table."""
        try:
            from app.db import get_activity_log_repository

            repo = get_activity_log_repository()
            await repo.log(
                project_id=project_id,
                event_type=event_type,
                category=category,
                message=message,
                details=details,
            )
        except Exception:
            logger.warning(
                "Failed to persist activity log -- pipeline will continue in degraded mode",
                extra={"project_id": str(project_id), "event_type": event_type},
                exc_info=True,
            )
            raise

    async def persist_phase_audit(
        self,
        project_id: UUID,
        *,
        phase: int,
        action: str,
        phase_name: str,
        entry: dict[str, Any],
        error: str | None = None,
    ) -> None:
        """Persist a phase-audit entry to the pipeline_audit table."""
        from app.db import get_pipeline_audit_repository

        repo = get_pipeline_audit_repository()
        await repo.create_entry(
            {
                "project_id": str(project_id),
                "phase": phase,
                "action": action,
                "phase_name": phase_name,
                "inputs": entry.get("inputs", {}),
                "outputs": entry.get("outputs", {}),
                "error_message": error,
                "metadata": {
                    "timestamp": entry["timestamp"],
                },
            }
        )

    # ------------------------------------------------------------------
    # Phase-to-status mapping
    # ------------------------------------------------------------------

    @staticmethod
    def map_phase_to_status(phase: Any, pipeline_status: str) -> str:
        """Map a pipeline phase + status string to a project-level status."""
        from app.models import ProjectStatus as _ProjectStatus
        from app.pipeline.phases import Phase as _Phase

        if pipeline_status in ["failed", "cancelled", "paused", "checkpoint"]:
            return pipeline_status

        if pipeline_status == "completed":
            return (
                _ProjectStatus.completed.value
                if hasattr(_ProjectStatus.completed, "value")
                else "completed"
            )

        phase_to_status = {
            _Phase.IDEATION: _ProjectStatus.ideation,
            _Phase.SCRIPT_GENERATION: _ProjectStatus.script_generation,
            _Phase.ASSET_GENERATION: _ProjectStatus.asset_generation,
            _Phase.SHOT_PROMPT_BUILDING: _ProjectStatus.asset_generation,
            _Phase.FRAME_GENERATION: _ProjectStatus.asset_generation,
            _Phase.VIDEO_GENERATION: _ProjectStatus.video_generation,
            _Phase.AUDIO_PRODUCTION: _ProjectStatus.audio_production,
            _Phase.ASSEMBLY_EXPORT: _ProjectStatus.assembly,
        }

        mapped = phase_to_status.get(phase, _ProjectStatus.draft)
        return mapped.value if hasattr(mapped, "value") else str(mapped)
