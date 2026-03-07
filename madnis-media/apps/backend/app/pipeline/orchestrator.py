from __future__ import annotations

import asyncio
import logging
from copy import deepcopy
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.config import settings
from app.models import ProjectStatus
from app.pipeline.bundle_store import ProductionBundleStore
from app.pipeline.phases import (
    Phase,
    PhaseHandler,
    PhaseResult,
    PipelineStatus,
    get_phase_handler,
)
from app.utils.request_context import get_request_context, set_request_context
from app.utils.websocket import (
    ASSET_GENERATED,
    ASSET_QC_RESULT,
    CHECKPOINT_REACHED,
    COST_UPDATED,
    PHASE_CHANGED,
    PIPELINE_COMPLETE,
    PIPELINE_ERROR,
    PIPELINE_PHASE_CHANGED,
    PIPELINE_PROGRESS,
    SHOT_FAILED,
    SHOT_VIDEO_COMPLETE,
    TIME_ESTIMATE,
    emit_asset_event,
    emit_pipeline_event,
    emit_processing_log,
    emit_shot_event,
)

logger = logging.getLogger(__name__)


class PipelineAction(str, Enum):
    START = "start"
    RESUME = "resume"
    PAUSE = "pause"
    CANCEL = "cancel"
    RETRY = "retry"
    APPROVE = "approve"
    REJECT = "reject"


class CheckpointData(BaseModel):
    phase: Phase
    context: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    user_action_required: bool = False
    action_type: Optional[str] = None


class PipelineOrchestrator:
    def __init__(self):
        self._running_pipelines: dict[UUID, asyncio.Task] = {}
        self._cancelled: set[UUID] = set()
        self._paused: set[UUID] = set()
        self._context_store: dict[UUID, dict[str, Any]] = {}
        self._bundle_store = ProductionBundleStore()
        self.max_retries = settings.PIPELINE_MAX_RETRIES
        self.retry_base_delay = settings.PIPELINE_RETRY_BASE_DELAY
        self.retry_max_delay = settings.PIPELINE_RETRY_MAX_DELAY
        # Lock for thread-safe state modifications
        self._state_lock = asyncio.Lock()

    async def start_pipeline(
        self, project_id: UUID, initial_context: dict[str, Any] | None = None
    ) -> None:
        logger.info("Pipeline start requested", extra={"project_id": str(project_id)})
        if project_id in self._running_pipelines:
            task = self._running_pipelines[project_id]
            if not task.done():
                raise ValueError(f"Pipeline already running for project {project_id}")

        self._cancelled.discard(project_id)
        self._paused.discard(project_id)

        context = initial_context or {}
        if not context:
            persisted = self._load_bundle_snapshot(project_id)
            if persisted and isinstance(persisted.get("context"), dict):
                context = persisted["context"]
        self._context_store[project_id] = context

        status = PipelineStatus(
            current_phase=Phase.IDEATION,
            status="running",
            started_at=datetime.now(UTC).isoformat(),
        )
        await self._save_status(project_id, status)
        self._save_bundle_snapshot(project_id, status, context, reason="pipeline_start")

        # Capture current request context to propagate to asyncio task
        request_ctx = get_request_context()

        async def _run_pipeline_with_context() -> None:
            set_request_context(request_ctx)
            await self._run_pipeline(project_id, context)

        task = asyncio.create_task(_run_pipeline_with_context())
        self._running_pipelines[project_id] = task
        logger.info(
            "Pipeline asyncio task created for project %s (task=%s)",
            project_id,
            task.get_name(),
        )
        await self._emit_processing_log(
            project_id,
            "info",
            "Pipeline task scheduled",
            {"phase": "ideation"},
        )

    async def resume_pipeline(self, project_id: UUID) -> None:
        logger.info("Pipeline resume requested", extra={"project_id": str(project_id)})
        if project_id in self._running_pipelines:
            task = self._running_pipelines[project_id]
            if not task.done():
                raise ValueError(f"Pipeline already running for project {project_id}")

        status = await self._load_status(project_id)
        if not status:
            raise ValueError(f"No pipeline state found for project {project_id}")

        self._cancelled.discard(project_id)
        self._paused.discard(project_id)

        persisted_context = self._load_bundle_context(project_id)
        context = self._context_store.get(project_id) or persisted_context or status.checkpoint_data
        if not isinstance(context, dict):
            context = {}
        self._context_store[project_id] = context

        status.status = "running"
        await self._save_status(project_id, status)
        self._save_bundle_snapshot(project_id, status, context, reason="pipeline_resume")

        # Capture current request context to propagate to asyncio task
        request_ctx = get_request_context()
        start_phase = status.current_phase

        async def _run_pipeline_with_context() -> None:
            set_request_context(request_ctx)
            await self._run_pipeline(project_id, context, start_phase)

        task = asyncio.create_task(_run_pipeline_with_context())
        self._running_pipelines[project_id] = task
        logger.info(
            "Pipeline resume asyncio task created for project %s (task=%s)",
            project_id,
            task.get_name(),
        )
        await self._emit_processing_log(
            project_id,
            "info",
            "Pipeline resumed",
            {"phase": self._phase_to_name(status.current_phase)},
        )

    async def pause_pipeline(self, project_id: UUID) -> None:
        logger.info("Pipeline pause requested", extra={"project_id": str(project_id)})
        async with self._state_lock:
            self._paused.add(project_id)

        status = await self._load_status(project_id)
        if status:
            status.status = "paused"
            await self._save_status(project_id, status)
            self._save_bundle_snapshot(
                project_id,
                status,
                self._context_store.get(project_id, {}),
                reason="pipeline_paused",
            )

    async def cancel_pipeline(self, project_id: UUID) -> None:
        logger.info("Pipeline cancel requested", extra={"project_id": str(project_id)})
        async with self._state_lock:
            self._cancelled.add(project_id)

        if project_id in self._running_pipelines:
            task = self._running_pipelines[project_id]
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        status = await self._load_status(project_id)
        if status:
            status.status = "cancelled"
            status.completed_at = datetime.now(UTC).isoformat()
            await self._save_status(project_id, status)
            self._save_bundle_snapshot(
                project_id,
                status,
                self._context_store.get(project_id, {}),
                reason="pipeline_cancelled_request",
            )

    async def handle_checkpoint(self, project_id: UUID, action: str, data: dict[str, Any]) -> None:
        status = await self._load_status(project_id)
        if not status:
            raise ValueError(f"No pipeline state found for project {project_id}")

        async with self._state_lock:
            context = self._context_store.get(project_id, {})

            if action == "approve":
                context.update(data)
                self._context_store[project_id] = context

        if action == "approve":
            # Advance to next phase before resuming (same logic as "skip")
            next_phase = self._get_next_phase(status.current_phase)
            if next_phase:
                status.current_phase = next_phase
                await self._save_status(project_id, status)
            self._save_bundle_snapshot(project_id, status, context, reason="checkpoint_approved")
            await self.resume_pipeline(project_id)

        elif action == "reject":
            async with self._state_lock:
                context["rejection_data"] = data
                self._context_store[project_id] = context
            status.retry_count += 1
            if status.retry_count >= self.max_retries:
                status.status = "failed"
                status.error = "Max retries exceeded after rejection"
                await self._save_status(project_id, status)
                self._save_bundle_snapshot(
                    project_id,
                    status,
                    context,
                    reason="checkpoint_rejected_failed",
                )
            else:
                self._save_bundle_snapshot(
                    project_id,
                    status,
                    context,
                    reason="checkpoint_rejected",
                )
                await self.resume_pipeline(project_id)

        elif action == "respond":
            async with self._state_lock:
                context.update(data)
                self._context_store[project_id] = context
            self._save_bundle_snapshot(project_id, status, context, reason="checkpoint_responded")
            await self.resume_pipeline(project_id)

        elif action == "skip":
            next_phase = self._get_next_phase(status.current_phase)
            if next_phase:
                status.current_phase = next_phase
                await self._save_status(project_id, status)
                self._save_bundle_snapshot(project_id, status, context, reason="checkpoint_skipped")
                await self.resume_pipeline(project_id)
            else:
                status.status = "completed"
                status.completed_at = datetime.now(UTC).isoformat()
                await self._save_status(project_id, status)
                self._save_bundle_snapshot(
                    project_id,
                    status,
                    context,
                    reason="checkpoint_skip_completed",
                )

    async def get_status(self, project_id: UUID) -> PipelineStatus | None:
        return await self._load_status(project_id)

    async def get_context(self, project_id: UUID) -> dict[str, Any]:
        if project_id in self._context_store:
            return self._context_store.get(project_id, {})
        persisted_context = self._load_bundle_context(project_id)
        if persisted_context:
            self._context_store[project_id] = persisted_context
            return persisted_context
        return {}

    async def update_context(self, project_id: UUID, context: dict[str, Any]) -> None:
        async with self._state_lock:
            if project_id in self._context_store:
                self._context_store[project_id].update(context)
            else:
                self._context_store[project_id] = context

        status = await self._load_status(project_id)
        if status is not None:
            self._save_bundle_snapshot(
                project_id,
                status,
                self._context_store.get(project_id, {}),
                reason="context_update",
            )

    async def get_bundle_snapshot(self, project_id: UUID) -> dict[str, Any] | None:
        return self._load_bundle_snapshot(project_id)

    async def get_prompts(self, project_id: UUID) -> list[dict[str, Any]]:
        context = await self.get_context(project_id)
        prompts = context.get("shot_prompts")
        if isinstance(prompts, list):
            return prompts
        return []

    async def update_prompt(
        self,
        project_id: UUID,
        prompt_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        context = await self.get_context(project_id)
        prompts = context.get("shot_prompts")
        if not isinstance(prompts, list):
            return None

        target: dict[str, Any] | None = None
        for prompt in prompts:
            if not isinstance(prompt, dict):
                continue
            if str(prompt.get("shot_id") or prompt.get("id") or "") != prompt_id:
                continue

            if updates.get("text") is not None:
                prompt["prompt"] = str(updates["text"])
            if updates.get("negative_prompt") is not None:
                prompt["negative_prompt"] = str(updates["negative_prompt"])
            if isinstance(updates.get("generation_params"), dict):
                merged_params = dict(prompt.get("generation_params") or {})
                merged_params.update(updates["generation_params"])
                prompt["generation_params"] = merged_params
            if isinstance(updates.get("references"), dict):
                merged_refs = dict(prompt.get("asset_references") or {})
                merged_refs.update(updates["references"])
                prompt["asset_references"] = merged_refs

            prompt["updated_at"] = datetime.now(UTC).isoformat()
            target = prompt
            break

        if target is None:
            return None

        await self.update_context(project_id, {"shot_prompts": prompts})
        return target

    async def mark_prompt_regeneration(
        self,
        project_id: UUID,
        prompt_id: str,
        feedback: str | None = None,
    ) -> dict[str, Any] | None:
        updated = await self.update_prompt(
            project_id,
            prompt_id,
            {
                "generation_params": {
                    "regenerate_requested": True,
                    "regenerate_feedback": feedback,
                    "regenerate_requested_at": datetime.now(UTC).isoformat(),
                }
            },
        )
        return updated

    async def sync_asset_replacement(
        self,
        project_id: UUID,
        *,
        asset_id: str,
        file_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        context = await self.get_context(project_id)
        changed = False

        asset_registry = context.get("asset_registry")
        if isinstance(asset_registry, dict):
            for key, entry in asset_registry.items():
                entries: list[dict[str, Any]] = []
                if isinstance(entry, dict):
                    entries = [entry]
                elif isinstance(entry, list):
                    entries = [item for item in entry if isinstance(item, dict)]

                for item in entries:
                    source_id = str(
                        item.get("id") or (item.get("metadata") or {}).get("source_id") or ""
                    )
                    if source_id != asset_id and str(key) != asset_id:
                        continue
                    item["url"] = file_url
                    item["storage_path"] = file_url
                    entry_metadata = dict(item.get("metadata") or {})
                    entry_metadata.update(metadata or {})
                    item["metadata"] = entry_metadata
                    changed = True

        prompts = context.get("shot_prompts")
        if isinstance(prompts, list):
            for prompt in prompts:
                if not isinstance(prompt, dict):
                    continue
                refs = prompt.get("asset_references")
                if not isinstance(refs, dict):
                    continue

                for ref_key, ref_value in refs.items():
                    if isinstance(ref_value, dict):
                        source_id = str(
                            ref_value.get("id")
                            or (ref_value.get("metadata") or {}).get("source_id")
                            or ""
                        )
                        if source_id == asset_id:
                            ref_value["url"] = file_url
                            ref_value["storage_path"] = file_url
                            changed = True
                    elif isinstance(ref_value, list):
                        for item in ref_value:
                            if not isinstance(item, dict):
                                continue
                            source_id = str(
                                item.get("id")
                                or (item.get("metadata") or {}).get("source_id")
                                or ""
                            )
                            if source_id != asset_id:
                                continue
                            item["url"] = file_url
                            item["storage_path"] = file_url
                            changed = True

        if changed:
            await self.update_context(
                project_id,
                {
                    "asset_registry": asset_registry,
                    "shot_prompts": prompts,
                },
            )

    def is_running(self, project_id: UUID) -> bool:
        if project_id not in self._running_pipelines:
            return False
        task = self._running_pipelines[project_id]
        return not task.done()

    def is_paused(self, project_id: UUID) -> bool:
        return project_id in self._paused

    def is_cancelled(self, project_id: UUID) -> bool:
        return project_id in self._cancelled

    async def _run_pipeline(
        self,
        project_id: UUID,
        context: dict[str, Any],
        start_phase: Phase = Phase.IDEATION,
    ) -> None:
        logger.info(
            "Pipeline execution loop started",
            extra={"project_id": str(project_id), "start_phase": self._phase_to_name(start_phase)},
        )
        current_phase: Phase | None = start_phase
        status = await self._load_status(project_id)

        if not status:
            initial_phase = current_phase or Phase.IDEATION
            status = PipelineStatus(
                current_phase=initial_phase,
                status="running",
                started_at=datetime.now(UTC).isoformat(),
            )
            await self._save_status(project_id, status)
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_bootstrap")

        try:
            while current_phase is not None:
                if project_id in self._cancelled:
                    status.status = "cancelled"
                    status.completed_at = datetime.now(UTC).isoformat()
                    await self._save_status(project_id, status)
                    return

                while project_id in self._paused:
                    await asyncio.sleep(1)
                    if project_id in self._cancelled:
                        return

                phase_name = self._phase_to_name(current_phase)
                logger.info(
                    "Pipeline phase started",
                    extra={"project_id": str(project_id), "phase": phase_name},
                )
                status.current_phase = current_phase
                status.status = "running"
                status.phase_progress = 0.0
                phase_window = status.phase_timestamps.get(phase_name, {})
                phase_window["started_at"] = datetime.now(UTC).isoformat()
                status.phase_timestamps[phase_name] = phase_window
                await self._save_status(project_id, status)
                self._save_bundle_snapshot(project_id, status, context, reason="phase_started")
                await self._log_activity(
                    project_id,
                    event_type="phase_started",
                    category="pipeline",
                    message=f"{phase_name} started",
                    details={"phase": phase_name},
                )
                await self._emit_pipeline(
                    project_id,
                    PIPELINE_PHASE_CHANGED,
                    {
                        "phase": phase_name,
                        "status": status.status,
                        "overall_progress": status.overall_progress,
                    },
                )
                await self._emit_pipeline(
                    project_id,
                    PHASE_CHANGED,
                    {
                        "phase": phase_name,
                        "status": status.status,
                        "overall_progress": status.overall_progress,
                    },
                )
                await self._emit_time_estimate(project_id, current_phase, status)

                handler = get_phase_handler(current_phase)

                is_valid = await handler.validate_input(project_id)
                if not is_valid:
                    status.status = "failed"
                    status.error = f"Input validation failed for phase {current_phase}"
                    phase_window = status.phase_timestamps.get(phase_name, {})
                    phase_window["failed_at"] = datetime.now(UTC).isoformat()
                    status.phase_timestamps[phase_name] = phase_window
                    await self._save_status(project_id, status)
                    self._save_bundle_snapshot(
                        project_id,
                        status,
                        context,
                        reason="phase_validation_failed",
                    )
                    await self._log_activity(
                        project_id,
                        event_type="phase_failed",
                        category="pipeline",
                        message=f"{phase_name} failed input validation",
                        details={"phase": phase_name, "error": status.error},
                    )
                    return

                result = await self._execute_with_retry(
                    handler,
                    project_id,
                    context,
                    phase_name=phase_name,
                )

                if not result.success:
                    logger.warning(
                        "Pipeline phase unsuccessful",
                        extra={
                            "project_id": str(project_id),
                            "phase": phase_name,
                            "checkpoint_required": result.checkpoint_required,
                            "error": result.error,
                        },
                    )
                    if result.checkpoint_required:
                        # Auto-approve checkpoint if flag is enabled
                        if settings.PIPELINE_AUTO_APPROVE_CHECKPOINTS:
                            logger.info(
                                "Auto-approving checkpoint for project %s at phase %s",
                                project_id,
                                phase_name,
                            )
                            await self._emit_pipeline(
                                project_id,
                                "checkpoint_auto_approved",
                                {
                                    "phase": phase_name,
                                    "context": context,
                                    "reason": "phase_unsuccessful_auto_approved",
                                },
                            )
                            await self._log_activity(
                                project_id,
                                event_type="checkpoint_auto_approved",
                                category="pipeline",
                                message=f"{phase_name} checkpoint auto-approved",
                                details={"phase": phase_name, "error": result.error},
                            )
                            # Advance to next phase and continue
                            next_phase = self._get_next_phase(current_phase)
                            if next_phase:
                                status.current_phase = next_phase
                                await self._save_status(project_id, status)
                            self._save_bundle_snapshot(
                                project_id, status, context, reason="checkpoint_auto_approved"
                            )
                            continue

                        status.status = "checkpoint"
                        status.checkpoint_data = {
                            "phase": current_phase,
                            "context": context,
                            "result_data": result.data,
                            "error": result.error,
                        }
                        phase_window = status.phase_timestamps.get(phase_name, {})
                        phase_window["checkpoint_at"] = datetime.now(UTC).isoformat()
                        status.phase_timestamps[phase_name] = phase_window
                        await self._save_status(project_id, status)
                        self._save_bundle_snapshot(
                            project_id,
                            status,
                            context,
                            reason="phase_checkpoint_required",
                        )
                        await self._emit_pipeline(
                            project_id,
                            CHECKPOINT_REACHED,
                            {
                                "phase": phase_name,
                                "context": status.checkpoint_data,
                                "error": result.error,
                            },
                        )
                        await self._log_activity(
                            project_id,
                            event_type="checkpoint_reached",
                            category="pipeline",
                            message=f"{phase_name} requires review",
                            details={"phase": phase_name, "error": result.error},
                        )
                        self._paused.add(project_id)
                        await self._emit_processing_log(
                            project_id,
                            "warning",
                            "Checkpoint reached, pipeline paused",
                            {"phase": phase_name, "error": result.error},
                        )
                        return
                    else:
                        status.status = "failed"
                        status.error = result.error
                        phase_window = status.phase_timestamps.get(phase_name, {})
                        phase_window["failed_at"] = datetime.now(UTC).isoformat()
                        status.phase_timestamps[phase_name] = phase_window
                        await self._save_status(project_id, status)
                        self._save_bundle_snapshot(
                            project_id,
                            status,
                            context,
                            reason="phase_failed",
                        )
                        await self._log_activity(
                            project_id,
                            event_type="phase_failed",
                            category="pipeline",
                            message=f"{phase_name} failed",
                            details={"phase": phase_name, "error": result.error},
                        )
                        return

                if result.data:
                    context.update(result.data)
                    context = self._normalize_bundle_context(context)
                    self._context_store[project_id] = context
                    self._save_bundle_snapshot(
                        project_id,
                        status,
                        context,
                        reason="phase_data_persisted",
                    )

                    await self._persist_phase_outputs(project_id, current_phase, result.data)

                    generated_assets: list[dict[str, Any]] = []
                    for asset_group in result.data.get("assets", {}).values():
                        generated_assets.extend(asset_group)
                    generated_assets.extend(result.data.get("frames", []))

                    for asset in generated_assets:
                        try:
                            await emit_asset_event(
                                str(project_id),
                                str(asset.get("id") or asset.get("shot_id") or ""),
                                ASSET_GENERATED,
                                {
                                    "asset_type": asset.get("type"),
                                    "url": asset.get("url"),
                                    "metadata": asset.get("metadata") or {},
                                },
                            )

                            qc_score = (asset.get("metadata") or {}).get("qc_score")
                            if qc_score is not None:
                                await emit_asset_event(
                                    str(project_id),
                                    str(asset.get("id") or asset.get("shot_id") or ""),
                                    ASSET_QC_RESULT,
                                    {
                                        "asset_type": asset.get("type"),
                                        "qc_score": qc_score,
                                        "passed": (asset.get("metadata") or {}).get(
                                            "qc_passed", True
                                        ),
                                        "issues": (asset.get("metadata") or {}).get(
                                            "qc_issues", []
                                        ),
                                    },
                                )
                        except Exception:
                            continue

                    for clip in result.data.get("video_clips", []):
                        try:
                            await emit_shot_event(
                                str(project_id),
                                str(clip.get("shot_id", "")),
                                SHOT_VIDEO_COMPLETE,
                                {
                                    "shot_id": clip.get("shot_id"),
                                    "video_url": clip.get("url"),
                                    "duration": clip.get("duration"),
                                },
                            )
                        except Exception:
                            continue

                    for failed_shot in result.data.get("failed_shots", []):
                        try:
                            await emit_shot_event(
                                str(project_id),
                                str(failed_shot.get("shot_id") or ""),
                                SHOT_FAILED,
                                {
                                    "shot_id": failed_shot.get("shot_id"),
                                    "error": failed_shot.get("error"),
                                    "phase": failed_shot.get("phase"),
                                },
                            )
                        except Exception:
                            continue

                    await self._log_activity(
                        project_id,
                        event_type="phase_outputs_persisted",
                        category="pipeline",
                        message=f"{phase_name} outputs persisted",
                        details={
                            "phase": phase_name,
                            "assets": len(generated_assets),
                            "clips": len(result.data.get("video_clips", [])),
                            "failed_shots": len(result.data.get("failed_shots", [])),
                        },
                    )

                status.phase_progress = 1.0
                status.overall_progress = (current_phase + 1) / len(Phase)
                phase_window = status.phase_timestamps.get(phase_name, {})
                phase_window["completed_at"] = datetime.now(UTC).isoformat()
                status.phase_timestamps[phase_name] = phase_window
                await self._save_status(project_id, status)
                self._save_bundle_snapshot(project_id, status, context, reason="phase_completed")
                await self._emit_pipeline(
                    project_id,
                    PIPELINE_PROGRESS,
                    {
                        "phase": phase_name,
                        "phase_progress": status.phase_progress,
                        "overall_progress": status.overall_progress,
                    },
                )
                await self._emit_cost_update(project_id, context, status)
                await self._log_activity(
                    project_id,
                    event_type="phase_completed",
                    category="pipeline",
                    message=f"{phase_name} completed",
                    details={
                        "phase": phase_name,
                        "overall_progress": status.overall_progress,
                    },
                )
                await self._emit_processing_log(
                    project_id,
                    "info",
                    "Pipeline phase completed",
                    {"phase": phase_name, "overall_progress": status.overall_progress},
                )

                if result.checkpoint_required:
                    # Auto-approve checkpoint if flag is enabled
                    if settings.PIPELINE_AUTO_APPROVE_CHECKPOINTS:
                        logger.info(
                            "Auto-approving checkpoint for project %s at phase %s",
                            project_id,
                            phase_name,
                        )
                        await self._emit_pipeline(
                            project_id,
                            "checkpoint_auto_approved",
                            {
                                "phase": phase_name,
                                "context": context,
                                "reason": "phase_completed_auto_approved",
                            },
                        )
                        await self._log_activity(
                            project_id,
                            event_type="checkpoint_auto_approved",
                            category="pipeline",
                            message=f"{phase_name} checkpoint auto-approved",
                            details={"phase": phase_name},
                        )
                        # Advance to next phase and continue
                        current_phase = result.next_phase
                        continue

                    status.status = "checkpoint"
                    status.checkpoint_data = {
                        "phase": current_phase,
                        "context": context,
                    }
                    phase_window = status.phase_timestamps.get(phase_name, {})
                    phase_window["checkpoint_at"] = datetime.now(UTC).isoformat()
                    status.phase_timestamps[phase_name] = phase_window
                    await self._save_status(project_id, status)
                    self._save_bundle_snapshot(
                        project_id,
                        status,
                        context,
                        reason="phase_completed_checkpoint",
                    )
                    await self._emit_pipeline(
                        project_id,
                        CHECKPOINT_REACHED,
                        {
                            "phase": phase_name,
                            "context": status.checkpoint_data,
                        },
                    )
                    await self._log_activity(
                        project_id,
                        event_type="checkpoint_reached",
                        category="pipeline",
                        message=f"{phase_name} checkpoint reached",
                        details={"phase": phase_name},
                    )
                    self._paused.add(project_id)
                    await self._emit_processing_log(
                        project_id,
                        "warning",
                        "Checkpoint reached after phase completion",
                        {"phase": phase_name},
                    )
                    return

                current_phase = result.next_phase

            status.status = "completed"
            status.overall_progress = 1.0
            status.completed_at = datetime.now(UTC).isoformat()
            await self._save_status(project_id, status)
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_completed")
            await self._emit_pipeline(
                project_id,
                PIPELINE_COMPLETE,
                {"status": status.status, "overall_progress": status.overall_progress},
            )
            await self._log_activity(
                project_id,
                event_type="pipeline_completed",
                category="pipeline",
                message="Pipeline completed successfully",
                details={"overall_progress": status.overall_progress},
            )
            await self._emit_processing_log(
                project_id,
                "info",
                "Pipeline completed successfully",
                {"overall_progress": status.overall_progress},
            )

        except asyncio.CancelledError:
            status.status = "cancelled"
            status.completed_at = datetime.now(UTC).isoformat()
            await self._save_status(project_id, status)
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_cancelled")
            await self._log_activity(
                project_id,
                event_type="pipeline_cancelled",
                category="pipeline",
                message="Pipeline cancelled",
                details={"phase": self._phase_to_name(status.current_phase)},
            )
            await self._emit_processing_log(
                project_id,
                "warning",
                "Pipeline cancelled",
                {"phase": self._phase_to_name(status.current_phase)},
            )
            raise
        except Exception as e:
            logger.exception(
                "Pipeline execution failed",
                extra={
                    "project_id": str(project_id),
                    "phase": self._phase_to_name(status.current_phase),
                },
            )
            status.status = "failed"
            status.error = str(e)
            phase_name = self._phase_to_name(status.current_phase)
            phase_window = status.phase_timestamps.get(phase_name, {})
            phase_window["failed_at"] = datetime.now(UTC).isoformat()
            status.phase_timestamps[phase_name] = phase_window
            await self._save_status(project_id, status)
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_exception")
            await self._emit_pipeline(
                project_id,
                PIPELINE_ERROR,
                {
                    "phase": phase_name,
                    "error": str(e),
                },
            )
            await self._log_activity(
                project_id,
                event_type="pipeline_failed",
                category="pipeline",
                message="Pipeline failed",
                details={"phase": phase_name, "error": str(e)},
            )
            await self._emit_processing_log(
                project_id,
                "error",
                "Pipeline execution failed",
                {"phase": phase_name, "error": str(e)},
            )

    async def _execute_with_retry(
        self,
        handler: PhaseHandler,
        project_id: UUID,
        context: dict[str, Any],
        phase_name: str,
    ) -> PhaseResult:
        status = await self._load_status(project_id)
        retry_count = status.retry_count if status else 0

        while retry_count <= self.max_retries:
            try:
                result = await handler.execute(project_id, context)

                if result.success:
                    if status:
                        status.retry_count = 0
                        await self._save_status(project_id, status)
                    return result

                if not result.checkpoint_required and retry_count < self.max_retries:
                    retry_count += 1
                    logger.warning(
                        "Retrying pipeline phase",
                        extra={
                            "project_id": str(project_id),
                            "phase": phase_name,
                            "attempt": retry_count,
                            "error": result.error,
                        },
                    )
                    retry_guidance = {
                        "phase": phase_name,
                        "attempt": retry_count,
                        "reason": result.error or "Transient generation failure",
                        "prompt_adjustment": (
                            "Increase determinism and simplify prompt constraints while "
                            "preserving core intent."
                        ),
                    }
                    context.setdefault("retry_guidance", {})[phase_name] = retry_guidance

                    if status:
                        status.retry_count = retry_count
                        status.retry_history.append(
                            {
                                "phase": phase_name,
                                "attempt": retry_count,
                                "error": result.error,
                                "guidance": retry_guidance,
                                "timestamp": datetime.now(UTC).isoformat(),
                            }
                        )
                        await self._save_status(project_id, status)

                    delay = min(
                        self.retry_base_delay * (2**retry_count),
                        self.retry_max_delay,
                    )
                    await self._emit_processing_log(
                        project_id,
                        "warning",
                        "Retrying phase after failure",
                        {
                            "phase": phase_name,
                            "attempt": retry_count,
                            "delay_seconds": delay,
                            "error": result.error,
                        },
                    )
                    await asyncio.sleep(delay)
                    continue

                return result

            except Exception as e:
                retry_count += 1
                logger.exception(
                    "Pipeline phase raised exception",
                    extra={
                        "project_id": str(project_id),
                        "phase": phase_name,
                        "attempt": retry_count,
                    },
                )
                if status:
                    status.retry_count = retry_count
                    status.retry_history.append(
                        {
                            "phase": phase_name,
                            "attempt": retry_count,
                            "error": str(e),
                            "timestamp": datetime.now(UTC).isoformat(),
                        }
                    )
                    await self._save_status(project_id, status)

                if retry_count > self.max_retries:
                    return PhaseResult(
                        success=False,
                        phase=status.current_phase if status else Phase.IDEATION,
                        error=f"Max retries exceeded: {str(e)}",
                        checkpoint_required=False,
                    )

                delay = min(
                    self.retry_base_delay * (2**retry_count),
                    self.retry_max_delay,
                )
                await self._emit_processing_log(
                    project_id,
                    "error",
                    "Phase execution threw exception, retry scheduled",
                    {"phase": phase_name, "attempt": retry_count, "delay_seconds": delay},
                )
                await asyncio.sleep(delay)

        return PhaseResult(
            success=False,
            phase=status.current_phase if status else Phase.IDEATION,
            error="Max retries exceeded",
            checkpoint_required=False,
        )

    def _get_next_phase(self, current_phase: Phase) -> Phase | None:
        phases = list(Phase)
        try:
            idx = phases.index(current_phase)
            if idx < len(phases) - 1:
                return phases[idx + 1]
        except ValueError:
            pass
        return None

    def _load_bundle_snapshot(self, project_id: UUID) -> dict[str, Any] | None:
        return self._bundle_store.load(project_id)

    def _load_bundle_context(self, project_id: UUID) -> dict[str, Any] | None:
        snapshot = self._load_bundle_snapshot(project_id)
        if snapshot and isinstance(snapshot.get("context"), dict):
            return deepcopy(snapshot["context"])
        return None

    def _normalize_bundle_context(self, context: dict[str, Any]) -> dict[str, Any]:
        normalized = deepcopy(context)
        if "shot_prompts" in normalized and "shot_queue" not in normalized:
            normalized["shot_queue"] = deepcopy(normalized.get("shot_prompts") or [])
        if "assets" in normalized and "asset_registry" not in normalized:
            normalized["asset_registry"] = deepcopy(normalized.get("assets") or {})
        if "video_clips" not in normalized:
            normalized["video_clips"] = []
        if "audio_assets" not in normalized:
            normalized["audio_assets"] = {"dialogue": [], "music": [], "sfx": []}
        return normalized

    def _save_bundle_snapshot(
        self,
        project_id: UUID,
        status: PipelineStatus,
        context: dict[str, Any],
        *,
        reason: str,
    ) -> None:
        try:
            normalized_context = self._normalize_bundle_context(context)
            self._bundle_store.save(
                project_id,
                status=status.model_dump(mode="json"),
                context=normalized_context,
                reason=reason,
            )
        except Exception:
            logger.exception(
                "Failed to save pipeline bundle snapshot",
                extra={"project_id": str(project_id), "reason": reason},
            )
            return

    @staticmethod
    def _phase_to_name(phase: Phase) -> str:
        return phase.name.lower()

    async def _emit_pipeline(
        self, project_id: UUID, event_type: str, payload: dict[str, Any]
    ) -> None:
        try:
            await emit_pipeline_event(str(project_id), event_type, payload)
        except Exception:
            logger.exception(
                "Failed to emit pipeline websocket event",
                extra={"project_id": str(project_id), "event_type": event_type},
            )

    async def _emit_processing_log(
        self,
        project_id: UUID,
        level: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        try:
            await emit_processing_log(str(project_id), level, message, details)
        except Exception:
            logger.exception(
                "Failed to emit processing log websocket event",
                extra={"project_id": str(project_id), "message": message},
            )

    async def _emit_time_estimate(
        self,
        project_id: UUID,
        phase: Phase,
        status: PipelineStatus | None = None,
    ) -> None:
        historical_durations: dict[str, int] = {}
        if status is not None:
            for phase_name, window in (status.phase_timestamps or {}).items():
                started_at = window.get("started_at")
                completed_at = window.get("completed_at")
                if not started_at or not completed_at:
                    continue
                try:
                    started_dt = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
                    completed_dt = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
                except Exception:
                    continue
                duration_seconds = max(0, int((completed_dt - started_dt).total_seconds()))
                if duration_seconds > 0:
                    historical_durations[phase_name] = duration_seconds

        remaining_seconds = 0
        for remaining_phase in list(Phase):
            if remaining_phase < phase:
                continue
            phase_name = self._phase_to_name(remaining_phase)
            if phase_name in historical_durations:
                remaining_seconds += historical_durations[phase_name]
                continue

            try:
                estimate = get_phase_handler(remaining_phase).get_estimated_time(project_id)
                remaining_seconds += estimate
            except Exception:
                continue

        if status is not None:
            status.last_time_estimate_seconds = remaining_seconds
            await self._save_status(project_id, status)

        await self._emit_pipeline(
            project_id,
            TIME_ESTIMATE,
            {
                "phase": self._phase_to_name(phase),
                "estimated_seconds": remaining_seconds,
            },
        )

    async def _emit_cost_update(
        self,
        project_id: UUID,
        context: dict[str, Any],
        status: PipelineStatus | None = None,
    ) -> None:
        total_cost = self._estimate_total_cost(context)

        if status is not None:
            status.last_cost_estimate = total_cost
            await self._save_status(project_id, status)

        await self._emit_pipeline(
            project_id,
            COST_UPDATED,
            {
                "total_cost": total_cost,
                "currency": "USD",
            },
        )

    async def _persist_phase_outputs(
        self,
        project_id: UUID,
        phase: Phase,
        data: dict[str, Any],
    ) -> None:
        try:
            if any(data.get(key) for key in ("idea_document", "creative_brief", "master_script")):
                from app.db import get_project_repository

                project_repo = get_project_repository()
                if data.get("idea_document"):
                    await project_repo.save_idea_document(project_id, data["idea_document"])
                if data.get("creative_brief"):
                    await project_repo.save_creative_brief(project_id, data["creative_brief"])
                if data.get("master_script"):
                    await project_repo.save_master_script(project_id, data["master_script"])

            if data.get("assets"):
                await self._persist_assets(
                    project_id,
                    data["assets"],
                    status="pending",
                    phase=phase,
                )

            if data.get("frames"):
                await self._persist_frames(project_id, data["frames"], phase=phase)

            if data.get("video_clips"):
                await self._persist_video_clips(project_id, data["video_clips"], phase=phase)

            if data.get("audio_assets"):
                await self._persist_audio_assets(project_id, data["audio_assets"], phase=phase)

            if data.get("failed_shots"):
                await self._persist_failed_shots(project_id, data["failed_shots"], phase=phase)

            if phase == Phase.ASSEMBLY_EXPORT and data.get("final_export"):
                await self._persist_export(project_id, data["final_export"])
        except Exception:
            logger.exception(
                "Failed to persist phase outputs",
                extra={"project_id": str(project_id), "phase": self._phase_to_name(phase)},
            )

    async def _persist_assets(
        self,
        project_id: UUID,
        assets: dict[str, list[dict[str, Any]]],
        status: str,
        phase: Phase,
    ) -> None:
        from app.db import get_asset_repository

        asset_repo = get_asset_repository()
        total_items = sum(len(group) for group in assets.values())
        processed = 0
        for group in assets.values():
            for entry in group:
                await self._upsert_asset(
                    asset_repo,
                    project_id,
                    entry,
                    status=status,
                )
                processed += 1
                await self._update_runtime_progress(project_id, phase, processed, total_items)

    async def _persist_frames(
        self,
        project_id: UUID,
        frames: list[dict[str, Any]],
        phase: Phase,
    ) -> None:
        from app.db import get_asset_repository

        asset_repo = get_asset_repository()
        total_items = max(len(frames), 1)
        for index, frame in enumerate(frames):
            frame_copy = {
                **frame,
                "id": f"start_frame:{frame.get('shot_id')}",
            }
            await self._upsert_asset(asset_repo, project_id, frame_copy, status="complete")
            await self._upsert_shot(
                project_id,
                shot_id=str(frame.get("shot_id") or ""),
                shot_type=(frame.get("metadata") or {}).get("shot_type"),
                duration=float((frame.get("metadata") or {}).get("duration") or 0),
                status="generating",
                order_index=index,
                action_description=frame.get("prompt"),
            )
            await self._update_runtime_progress(project_id, phase, index + 1, total_items)

    async def _persist_video_clips(
        self,
        project_id: UUID,
        clips: list[dict[str, Any]],
        phase: Phase,
    ) -> None:
        from app.db import get_asset_repository

        asset_repo = get_asset_repository()
        total_items = max(len(clips), 1)
        for index, clip in enumerate(clips):
            clip_copy = {
                **clip,
                "id": f"video_clip:{clip.get('shot_id')}",
            }
            await self._upsert_asset(asset_repo, project_id, clip_copy, status="complete")
            await self._upsert_shot(
                project_id,
                shot_id=str(clip.get("shot_id") or ""),
                shot_type=(clip.get("metadata") or {}).get("shot_type"),
                duration=float(clip.get("duration") or 0),
                status="complete",
                order_index=index,
            )
            await self._update_runtime_progress(project_id, phase, index + 1, total_items)

    async def _persist_audio_assets(
        self,
        project_id: UUID,
        audio_assets: dict[str, list[dict[str, Any]]],
        phase: Phase,
    ) -> None:
        from app.db import get_asset_repository

        asset_repo = get_asset_repository()
        total_items = sum(len(group) for group in audio_assets.values())
        processed = 0
        for group_name, tracks in audio_assets.items():
            for index, track in enumerate(tracks):
                track_copy = {
                    **track,
                    "id": f"audio:{group_name}:{track.get('shot_id', 'global')}:{index + 1}",
                }
                await self._upsert_asset(asset_repo, project_id, track_copy, status="complete")
                processed += 1
                await self._update_runtime_progress(project_id, phase, processed, total_items)

    async def _persist_failed_shots(
        self,
        project_id: UUID,
        failed_shots: list[dict[str, Any]],
        phase: Phase,
    ) -> None:
        total_items = max(len(failed_shots), 1)
        for index, failed in enumerate(failed_shots):
            await self._upsert_shot(
                project_id,
                shot_id=str(failed.get("shot_id") or ""),
                shot_type=(failed.get("metadata") or {}).get("shot_type"),
                duration=float(failed.get("duration") or 0),
                status="failed",
                order_index=index,
                action_description=failed.get("error"),
            )
            await self._update_runtime_progress(project_id, phase, index + 1, total_items)

    async def _update_runtime_progress(
        self,
        project_id: UUID,
        phase: Phase,
        processed: int,
        total: int,
    ) -> None:
        if total <= 0:
            return

        status = await self._load_status(project_id)
        if status is None or status.status not in {"running", "checkpoint"}:
            return

        fraction = min(max(processed / total, 0.0), 1.0)
        phase_progress = min(0.95, 0.1 + (0.85 * fraction))
        if phase_progress <= status.phase_progress:
            return

        status.phase_progress = phase_progress
        status.overall_progress = (phase.value + phase_progress) / len(Phase)
        await self._save_status(project_id, status)

        await self._emit_pipeline(
            project_id,
            PIPELINE_PROGRESS,
            {
                "phase": self._phase_to_name(phase),
                "phase_progress": status.phase_progress,
                "overall_progress": status.overall_progress,
            },
        )

    async def _upsert_asset(
        self,
        asset_repo: Any,
        project_id: UUID,
        entry: dict[str, Any],
        status: str,
    ) -> None:
        if not hasattr(asset_repo, "create_asset"):
            return

        metadata = dict(entry.get("metadata") or {})
        source_id = str(entry.get("id") or entry.get("shot_id") or "")
        if source_id:
            metadata.setdefault("source_id", source_id)
        if entry.get("prompt"):
            metadata.setdefault("prompt", entry.get("prompt"))
        if entry.get("file_size") is not None:
            metadata["file_size"] = entry.get("file_size")

        existing_id: UUID | None = None
        if source_id and hasattr(asset_repo, "get_by_project"):
            existing_assets = await asset_repo.get_by_project(project_id)
            for existing in existing_assets:
                existing_source = (existing.get("metadata") or {}).get("source_id")
                if existing_source == source_id:
                    existing_id = self._coerce_uuid(existing.get("id"))
                    break

        payload = {
            "status": status,
            "file_url": entry.get("url"),
            "metadata": metadata,
        }
        for relation_key in ("shot_id", "character_id", "location_id"):
            if entry.get(relation_key) is not None:
                payload[relation_key] = entry.get(relation_key)

        if existing_id and hasattr(asset_repo, "update_asset"):
            await asset_repo.update_asset(existing_id, payload)
            return

        create_kwargs = {
            "project_id": project_id,
            "asset_type": entry.get("type") or "image",
            "file_url": entry.get("url"),
            "metadata": metadata,
            "status": status,
        }
        if source_id:
            create_kwargs["asset_id"] = source_id
        for relation_key in ("shot_id", "character_id", "location_id"):
            if entry.get(relation_key) is not None:
                create_kwargs[relation_key] = entry.get(relation_key)

        await asset_repo.create_asset(**create_kwargs)

    async def _upsert_shot(
        self,
        project_id: UUID,
        shot_id: str,
        shot_type: str | None,
        duration: float,
        status: str,
        order_index: int,
        action_description: str | None = None,
    ) -> None:
        if not shot_id:
            return

        from app.db import get_shot_repository

        shot_repo = get_shot_repository()
        payload = {
            "duration_seconds": duration if duration > 0 else 4.0,
            "status": status,
            "order_index": order_index,
        }
        if action_description is not None:
            payload["action_description"] = action_description

        existing = None
        if hasattr(shot_repo, "get_by_shot_ref"):
            existing = await shot_repo.get_by_shot_ref(shot_id)

        if existing and hasattr(shot_repo, "update_shot"):
            await shot_repo.update_shot(shot_id, payload)
            return

        if hasattr(shot_repo, "create"):
            await shot_repo.create(
                {
                    "project_id": str(project_id),
                    "shot_id": shot_id,
                    "shot_type": shot_type or "medium_shot",
                    "duration_seconds": payload["duration_seconds"],
                    "status": status,
                    "order_index": order_index,
                    "action_description": action_description,
                    "camera_movement": "static",
                    "characters_present": [],
                    "props_present": [],
                    "dialogue": [],
                    "generation_strategy": {},
                    "continuity_notes": "",
                    "sfx_cues": [],
                }
            )

    async def _persist_export(self, project_id: UUID, export_data: dict[str, Any]) -> None:
        from app.db import get_export_repository

        export_repo = get_export_repository()
        target_payload = {
            "status": "complete",
            "progress": 1.0,
            "output_url": export_data.get("url"),
            "error_message": None,
            "format": export_data.get("format") or "mp4",
            "resolution": export_data.get("resolution") or "1080p",
        }

        if hasattr(export_repo, "get_by_project") and hasattr(export_repo, "update"):
            existing = await export_repo.get_by_project(project_id, limit=1)
            if existing:
                export_id = self._coerce_uuid(existing[0].get("id"))
                if export_id is not None:
                    await export_repo.update(export_id, target_payload)
                    return

        if hasattr(export_repo, "create_export"):
            export_format = str(target_payload["format"])
            export_resolution = str(target_payload["resolution"])
            created = await export_repo.create_export(
                project_id=project_id,
                format=export_format,
                resolution=export_resolution,
            )
            if hasattr(export_repo, "update"):
                created_id = self._coerce_uuid(created.get("id"))
                if created_id is not None:
                    await export_repo.update(created_id, target_payload)

    @staticmethod
    def _coerce_uuid(value: Any) -> UUID | None:
        try:
            return UUID(str(value))
        except Exception:
            return None

    async def _log_activity(
        self,
        project_id: UUID,
        event_type: str,
        category: str,
        message: str,
        details: dict[str, Any],
    ) -> None:
        try:
            from app.db import get_activity_log_repository

            repo = get_activity_log_repository()
            if hasattr(repo, "log"):
                await repo.log(
                    project_id=project_id,
                    event_type=event_type,
                    category=category,
                    message=message,
                    details=details,
                )
        except Exception:
            logger.exception(
                "Failed to persist activity log",
                extra={"project_id": str(project_id), "event_type": event_type},
            )

    def _estimate_total_cost(self, context: dict[str, Any]) -> float:
        assets = context.get("assets") or {}
        style_frames = len(assets.get("style_frames") or [])
        character_refs = len(assets.get("character_references") or [])
        locations = len(assets.get("locations") or [])
        props = len(assets.get("props") or [])
        start_frames = len(assets.get("start_frames") or [])
        video_clips = len(context.get("video_clips") or [])

        audio_assets = context.get("audio_assets") or {}
        dialogue = len(audio_assets.get("dialogue") or [])
        music = len(audio_assets.get("music") or [])
        sfx = len(audio_assets.get("sfx") or [])

        total = (
            style_frames * 0.04
            + character_refs * 0.03
            + locations * 0.03
            + props * 0.02
            + start_frames * 0.03
            + video_clips * 0.18
            + dialogue * 0.02
            + music * 0.05
            + sfx * 0.01
        )
        return round(total, 2)

    async def _save_status(self, project_id: UUID, status: PipelineStatus) -> None:
        try:
            from app.db import get_project_repository

            repo = get_project_repository()
            update_data = {
                "pipeline_status": status.model_dump(mode="json"),
                "status": self._map_phase_to_status(status.current_phase, status.status),
            }
            await repo.update(project_id, update_data)
        except Exception:
            logger.exception(
                "Failed to save pipeline status",
                extra={"project_id": str(project_id), "status": status.status},
            )

    async def _load_status(self, project_id: UUID) -> PipelineStatus | None:
        try:
            from app.db import get_project_repository

            repo = get_project_repository()
            project = await repo.get(project_id)
            if project and project.get("pipeline_status"):
                return PipelineStatus(**project["pipeline_status"])
        except Exception:
            logger.exception(
                "Failed to load pipeline status",
                extra={"project_id": str(project_id)},
            )
        return None

    def _map_phase_to_status(self, phase: Phase, pipeline_status: str) -> str:
        if pipeline_status in ["failed", "cancelled", "paused", "checkpoint"]:
            return pipeline_status

        if pipeline_status == "completed":
            return (
                ProjectStatus.completed.value
                if hasattr(ProjectStatus.completed, "value")
                else "completed"
            )

        phase_to_status = {
            Phase.IDEATION: ProjectStatus.ideation,
            Phase.SCRIPT_GENERATION: ProjectStatus.script_generation,
            Phase.ASSET_GENERATION: ProjectStatus.asset_generation,
            Phase.SHOT_PROMPT_BUILDING: ProjectStatus.asset_generation,
            Phase.FRAME_GENERATION: ProjectStatus.asset_generation,
            Phase.VIDEO_GENERATION: ProjectStatus.video_generation,
            Phase.AUDIO_PRODUCTION: ProjectStatus.audio_production,
            Phase.ASSEMBLY_EXPORT: ProjectStatus.assembly,
        }

        mapped = phase_to_status.get(phase, ProjectStatus.draft)
        return mapped.value if hasattr(mapped, "value") else str(mapped)


_pipeline_orchestrator: PipelineOrchestrator | None = None


def get_pipeline_orchestrator() -> PipelineOrchestrator:
    global _pipeline_orchestrator
    if _pipeline_orchestrator is None:
        _pipeline_orchestrator = PipelineOrchestrator()
    return _pipeline_orchestrator


async def start_pipeline_for_project(
    project_id: UUID,
    initial_idea: str,
    context: dict[str, Any] | None = None,
) -> None:
    orchestrator = get_pipeline_orchestrator()
    pipeline_context = context or {"initial_idea": initial_idea}
    if pipeline_context.get("initial_idea") is None:
        pipeline_context["initial_idea"] = initial_idea
    await orchestrator.start_pipeline(project_id, pipeline_context)


async def resume_pipeline_for_project(project_id: UUID) -> None:
    orchestrator = get_pipeline_orchestrator()
    await orchestrator.resume_pipeline(project_id)


async def pause_pipeline_for_project(project_id: UUID) -> None:
    orchestrator = get_pipeline_orchestrator()
    await orchestrator.pause_pipeline(project_id)


async def cancel_pipeline_for_project(project_id: UUID) -> None:
    orchestrator = get_pipeline_orchestrator()
    await orchestrator.cancel_pipeline(project_id)


async def get_pipeline_status(project_id: UUID) -> PipelineStatus | None:
    orchestrator = get_pipeline_orchestrator()
    return await orchestrator.get_status(project_id)


async def handle_pipeline_checkpoint(project_id: UUID, action: str, data: dict[str, Any]) -> None:
    orchestrator = get_pipeline_orchestrator()
    await orchestrator.handle_checkpoint(project_id, action, data)


async def get_pipeline_prompts(project_id: UUID) -> list[dict[str, Any]]:
    orchestrator = get_pipeline_orchestrator()
    return await orchestrator.get_prompts(project_id)


async def update_pipeline_prompt(
    project_id: UUID,
    prompt_id: str,
    updates: dict[str, Any],
) -> dict[str, Any] | None:
    orchestrator = get_pipeline_orchestrator()
    return await orchestrator.update_prompt(project_id, prompt_id, updates)


async def regenerate_pipeline_prompt(
    project_id: UUID,
    prompt_id: str,
    feedback: str | None = None,
) -> dict[str, Any] | None:
    orchestrator = get_pipeline_orchestrator()
    return await orchestrator.mark_prompt_regeneration(project_id, prompt_id, feedback)


async def sync_pipeline_asset_replacement(
    project_id: UUID,
    *,
    asset_id: str,
    file_url: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    orchestrator = get_pipeline_orchestrator()
    await orchestrator.sync_asset_replacement(
        project_id,
        asset_id=asset_id,
        file_url=file_url,
        metadata=metadata,
    )
