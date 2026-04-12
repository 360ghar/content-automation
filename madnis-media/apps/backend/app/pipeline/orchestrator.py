from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import time
from copy import deepcopy
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional
from uuid import UUID

if TYPE_CHECKING:
    from app.db.protocols import AssetRepo
    from app.pipeline.distributed_lock import PipelineLock

from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

from app.core.config import settings
from app.pipeline.bundle_snapshots import (
    build_bundle_snapshot_payload,
    normalize_bundle_context,
)
from app.pipeline.bundle_store import ProductionBundleStore
from app.pipeline.cost_tracker import CostTracker
from app.pipeline.persistence import (
    PipelinePersistence,
)
from app.pipeline.persistence import (
    _coerce_uuid as coerce_uuid,
)
from app.pipeline.phases import (
    Phase,
    PhaseExecutionError,
    PhaseHandler,
    PhaseResult,
    PipelineScope,
    PipelineStage,
    PipelineStatus,
    get_phase_handler,
    get_stage_for_phase,
    stage_index,
    weighted_overall_progress,
)
from app.pipeline.runtime_records import (
    append_audit_log_entry,
    append_generation_attempt,
    append_pipeline_prompt,
    append_prompt_version,
)
from app.utils.request_context import get_request_context, set_request_context
from app.utils.trace_context import clear_trace_context, set_trace_context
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
    emit_scope_reached,
    emit_shot_event,
    emit_stage_complete,
)
from app.utils.websocket import (
    manager as websocket_manager,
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


class PipelinePersistenceGateway:
    """Thin adapter that decouples the orchestrator from repository implementations.

    Repository contracts are defined by Protocol interfaces in ``app.db.protocols``.
    Each method still gracefully degrades on unexpected errors so that the
    pipeline can continue in degraded mode.
    """

    async def project_exists(self, project_id: UUID) -> bool:
        from app.db import get_project_repository

        repo = get_project_repository()
        result = await repo.get_by_id(project_id)
        return result is not None

    async def create_prompt_version(self, data: dict[str, Any]) -> None:
        from app.db import get_prompt_version_repository

        repo = get_prompt_version_repository()
        await repo.create_version(data)

    async def create_generation_attempt(self, data: dict[str, Any]) -> None:
        from app.db import get_generation_attempt_repository

        repo = get_generation_attempt_repository()
        await repo.create_attempt(data)

    async def save_pipeline_prompt(
        self,
        *,
        project_id: UUID,
        phase: str,
        prompt_type: str,
        prompt_text: str,
        entity_id: str | None = None,
        entity_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        from app.db import get_pipeline_prompt_repository

        repo = get_pipeline_prompt_repository()
        await repo.save_prompt(
            project_id=project_id,
            phase=phase,
            prompt_type=prompt_type,
            prompt_text=prompt_text,
            entity_id=entity_id,
            entity_type=entity_type,
            metadata=metadata or {},
        )


class _InProcessPipelineLock:
    """Fallback in-process pipeline lock used when no distributed lock is configured.

    Uses per-project asyncio.Lock instances so that concurrent ``start_pipeline``
    calls within the same process are still serialised correctly.

    Implements the same public interface as :class:`PipelineLock`
    (``acquire``, ``release``, ``heartbeat``, ``assert_owned``) so the
    orchestrator can treat both lock types interchangeably without a
    runtime isinstance check.  The heartbeat and assert_owned methods are
    trivially correct for the in-process case: as long as this instance
    still holds the asyncio lock, no other instance in the same process
    can have reclaimed it.
    """

    def __init__(self) -> None:
        self._locks: dict[UUID, asyncio.Lock] = {}
        self._holders: set[UUID] = set()

    def _get_lock(self, project_id: UUID) -> asyncio.Lock:
        if project_id not in self._locks:
            self._locks[project_id] = asyncio.Lock()
        return self._locks[project_id]

    async def acquire(self, project_id: UUID) -> bool:
        lock = self._get_lock(project_id)
        try:
            await asyncio.wait_for(lock.acquire(), timeout=0)
        except TimeoutError:
            return False
        self._holders.add(project_id)
        return True

    async def release(self, project_id: UUID) -> None:
        if project_id in self._holders:
            self._holders.discard(project_id)
            lock = self._locks.get(project_id)
            if lock and lock.locked():
                lock.release()

    async def heartbeat(self, project_id: UUID) -> bool:
        """Return True if we still hold the in-process lock for ``project_id``.

        The in-process lock cannot be reclaimed by another instance within
        the same process, so the only way to lose it is to have called
        :meth:`release` (or never to have acquired it).  Mirrors
        :class:`PipelineLock.heartbeat` so callers can treat both
        implementations interchangeably.
        """
        return project_id in self._holders

    async def assert_owned(self, project_id: UUID) -> None:
        """Raise :class:`PipelineLockLost` if this instance no longer owns the lock."""
        if project_id not in self._holders:
            # Local import avoids a top-level cycle between
            # app.pipeline.orchestrator and app.core.exceptions.
            from app.core.exceptions import PipelineLockLost

            raise PipelineLockLost(project_id=str(project_id))


class PipelineOrchestrator:
    # Process-wide flag — ensures the missing auth warning fires once globally,
    # not once per orchestrator instance.
    _missing_system_auth_warning_emitted: bool = False

    def __init__(
        self,
        *,
        persistence_gateway: PipelinePersistenceGateway | None = None,
        bundle_store: ProductionBundleStore | None = None,
    ):
        self._running_pipelines: dict[UUID, asyncio.Task] = {}
        self._cancelled: set[UUID] = set()
        self._paused: set[UUID] = set()
        # Tracks which project_ids currently hold the pipeline lock so that
        # _run_pipeline's finally block only releases it when it was acquired.
        self._lock_held: set[UUID] = set()
        self._resume_events: dict[UUID, asyncio.Event] = {}
        self._context_store: dict[UUID, dict[str, Any]] = {}
        self._context_timestamps: dict[UUID, float] = {}  # monotonic time of last access
        self._cost_trackers: dict[UUID, CostTracker] = {}
        self._bundle_store = bundle_store or ProductionBundleStore()
        self._persistence_gateway = persistence_gateway or PipelinePersistenceGateway()
        # Extracted persistence helper — receives callables so it can resolve
        # request context and persistence mode without holding a back-reference.
        self._persistence = PipelinePersistence(
            prepare_request_context=self._prepare_pipeline_request_context,
            persistence_mode_fn=self._persistence_mode,
        )
        self.max_retries = settings.PIPELINE_MAX_RETRIES
        self.retry_base_delay = settings.PIPELINE_RETRY_BASE_DELAY
        self.retry_max_delay = settings.PIPELINE_RETRY_MAX_DELAY
        self._progress_lock = asyncio.Lock()
        self._persistence_semaphore = asyncio.Semaphore(
            max(
                settings.PIPELINE_IMAGE_CONCURRENCY,
                settings.PIPELINE_VIDEO_CONCURRENCY,
                settings.PIPELINE_AUDIO_CONCURRENCY,
                4,
            )
        )
        # Lock for thread-safe state modifications
        self._state_lock = asyncio.Lock()
        # Distributed pipeline lock — defaults to an in-process implementation so
        # there is always a working lock even when set_pipeline_lock() is never
        # called (e.g. when SUPABASE_SERVICE_KEY is absent in dev/test).
        self._pipeline_lock: PipelineLock | _InProcessPipelineLock = _InProcessPipelineLock()
        self._context_ttl_seconds: float = 24 * 60 * 60  # 24 hours
        self._context_max_entries: int = 200

    def set_pipeline_lock(self, lock: PipelineLock) -> None:
        """Inject a distributed lock instance (typically at startup).

        Replaces the default in-process lock with the provided distributed lock.
        """
        self._pipeline_lock = lock

    async def _release_pipeline_lock(self, project_id: UUID) -> None:
        """Release the distributed pipeline lock, logging but never raising.

        Only releases if the lock was actually acquired (guarded by _lock_held) to
        avoid double-release races when CancelledError is raised mid-finally.
        """
        if project_id not in self._lock_held:
            return
        self._lock_held.discard(project_id)
        if self._pipeline_lock is None:
            return
        try:
            await self._pipeline_lock.release(project_id)
        except Exception:
            logger.warning(
                "Failed to release pipeline lock",
                extra={"project_id": str(project_id)},
                exc_info=True,
            )

    def _set_context(self, project_id: UUID, context: dict[str, Any]) -> None:
        """Store pipeline context with timestamp for TTL eviction."""
        self._context_store[project_id] = context
        self._context_timestamps[project_id] = time.monotonic()
        # Opportunistic eviction of stale entries when store grows large
        if len(self._context_store) > self._context_max_entries:
            self._evict_stale_contexts()

    def _evict_stale_contexts(self) -> None:
        """Remove context entries for projects that are no longer running and have expired."""
        now = time.monotonic()
        to_remove: list[UUID] = []
        for pid, ts in self._context_timestamps.items():
            if pid in self._running_pipelines:
                task = self._running_pipelines[pid]
                if not task.done():
                    continue  # Still running, keep it
            if now - ts > self._context_ttl_seconds:
                to_remove.append(pid)
        for pid in to_remove:
            self._context_store.pop(pid, None)
            self._context_timestamps.pop(pid, None)

    async def _background_eviction_loop(self, interval_seconds: float = 300.0) -> None:
        """Periodically evict stale pipeline contexts so idle servers release memory."""
        while True:
            try:
                await asyncio.sleep(interval_seconds)
                self._evict_stale_contexts()
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("Unexpected error in background context eviction loop")

    def start_background_eviction(self, interval_seconds: float = 300.0) -> asyncio.Task:
        """Start the periodic background eviction task and return it.

        Call this once at application startup (e.g., inside the lifespan context
        manager).  The returned task should be cancelled during shutdown.
        """
        return asyncio.create_task(
            self._background_eviction_loop(interval_seconds),
            name="pipeline-context-eviction",
        )

    @staticmethod
    def _effective_qc_required(preferences: dict[str, Any]) -> bool:
        return bool(settings.QC_ENABLED and preferences.get("qc_required", False))

    @staticmethod
    def _effective_require_approval(preferences: dict[str, Any]) -> bool:
        return bool(preferences.get("require_approval", False))

    def _should_auto_approve(self, scope: PipelineScope) -> bool:
        return bool(settings.PIPELINE_AUTO_APPROVE_CHECKPOINTS or not scope.require_approval)

    def _require_background_persistence(self) -> None:
        if settings.SUPABASE_SERVICE_KEY:
            return
        raise RuntimeError("SUPABASE_SERVICE_KEY is required for background pipeline persistence")

    def _effective_pipeline_request_context(self, *, force_admin: bool = False) -> dict[str, Any]:
        request_ctx = dict(get_request_context())
        access_token = request_ctx.get("access_token")

        if force_admin:
            if settings.SUPABASE_SERVICE_KEY:
                request_ctx.pop("access_token", None)
                request_ctx["use_admin"] = True
                request_ctx.pop("pipeline_auth_unavailable", None)
                return request_ctx
            request_ctx.pop("use_admin", None)
            request_ctx["pipeline_auth_unavailable"] = True
            return request_ctx

        if request_ctx.get("use_admin") is True and settings.SUPABASE_SERVICE_KEY:
            request_ctx.pop("access_token", None)
            request_ctx.pop("pipeline_auth_unavailable", None)
            return request_ctx

        if isinstance(access_token, str) and access_token:
            request_ctx.pop("use_admin", None)
            request_ctx.pop("pipeline_auth_unavailable", None)
            return request_ctx

        if settings.SUPABASE_SERVICE_KEY:
            request_ctx["use_admin"] = True
            request_ctx.pop("pipeline_auth_unavailable", None)
            return request_ctx

        request_ctx.pop("use_admin", None)
        request_ctx["pipeline_auth_unavailable"] = True
        if not type(self)._missing_system_auth_warning_emitted:
            logger.warning(
                "Pipeline has no request auth and no SUPABASE_SERVICE_KEY; privileged database access may be skipped"
            )
            type(self)._missing_system_auth_warning_emitted = True
        return request_ctx

    def _prepare_pipeline_request_context(self, *, force_admin: bool = False) -> dict[str, Any]:
        request_ctx = self._effective_pipeline_request_context(force_admin=force_admin)
        set_request_context(request_ctx)
        return request_ctx

    @staticmethod
    def _clear_status_error(status: PipelineStatus) -> None:
        status.error = None
        status.error_message = None
        status.error_code = None
        status.error_type = None
        status.failed_stage = None
        status.retriable = False

    @staticmethod
    def _apply_status_error(
        status: PipelineStatus,
        *,
        error_message: str | None,
        error_code: str | None = None,
        error_type: str | None = None,
        failed_stage: str | None = None,
        retriable: bool = False,
    ) -> None:
        status.error = error_message
        status.error_message = error_message
        status.error_code = error_code
        status.error_type = error_type
        status.failed_stage = failed_stage
        status.retriable = retriable
        status.last_error_code = error_code
        status.last_error_stage = failed_stage

    @staticmethod
    def _persistence_mode() -> str:
        if settings.SUPABASE_SERVICE_KEY:
            return "service_role"
        request_ctx = get_request_context()
        if request_ctx.get("use_admin") is True:
            return "admin"
        if request_ctx.get("access_token"):
            return "user_token"
        return "unavailable"

    def _stamp_status_for_persistence(self, status: PipelineStatus) -> None:
        status.status_revision = max(int(status.status_revision or 0) + 1, 1)
        status.last_persisted_at = datetime.now(UTC).isoformat()
        status.persistence_mode = self._persistence_mode()

    def _status_error_payload(self, result: PhaseResult) -> dict[str, Any]:
        error_message = result.error_message or result.error or "Pipeline phase failed"
        return {
            "error_message": error_message,
            "error_code": result.error_code,
            "error_type": result.error_type,
            "failed_stage": result.failed_stage,
            "retriable": result.retriable,
        }

    def _cleanup_completed_tasks(self) -> None:
        """Remove entries from _running_pipelines whose tasks have finished.

        The done-callback on each task normally handles removal, but if many
        pipelines complete in quick succession the callbacks may not have fired
        yet.  This sweep ensures the dict stays bounded.
        """
        done_ids = [pid for pid, task in self._running_pipelines.items() if task.done()]
        for pid in done_ids:
            self._running_pipelines.pop(pid, None)

    def _track_pipeline_task(self, project_id: UUID, task: asyncio.Task) -> None:
        self._cleanup_completed_tasks()
        self._running_pipelines[project_id] = task

        def _cleanup(completed_task: asyncio.Task) -> None:
            current_task = self._running_pipelines.get(project_id)
            if current_task is completed_task:
                self._running_pipelines.pop(project_id, None)

        task.add_done_callback(_cleanup)

    async def _cleanup_terminal_pipeline_state(self, project_id: UUID) -> None:
        async with self._state_lock:
            self._context_store.pop(project_id, None)
            self._context_timestamps.pop(project_id, None)
            self._cost_trackers.pop(project_id, None)
            self._paused.discard(project_id)
            self._cancelled.discard(project_id)
            self._lock_held.discard(project_id)
            event = self._resume_events.pop(project_id, None)
            if event:
                event.set()  # Unblock any waiters before cleanup
        websocket_manager.clear_buffer(str(project_id))

    def _coerce_phase(self, value: Any) -> Phase | None:
        if isinstance(value, Phase):
            return value
        if isinstance(value, int):
            try:
                return Phase(value)
            except ValueError:
                return None
        if isinstance(value, str):
            try:
                return Phase(int(value))
            except (TypeError, ValueError):
                pass
            for phase in Phase:
                if phase.name.lower() == value.lower() or self._phase_to_name(phase) == value:
                    return phase
        return None

    def _boundary_resume_phase(self, status: PipelineStatus) -> Phase | None:
        if status.status not in {"stage_complete", "scope_reached"}:
            return None
        if not status.checkpoint_data:
            return None
        return self._coerce_phase(status.checkpoint_data.get("resume_phase"))

    @staticmethod
    def _set_boundary_checkpoint_data(
        status: PipelineStatus,
        next_phase: Phase | None,
        completed_stage: PipelineStage,
        next_stage: PipelineStage | None,
    ) -> None:
        status.checkpoint_data = {
            "resume_phase": next_phase,
            "completed_stage": completed_stage.value,
            "next_stage": next_stage.value if next_stage else None,
        }

    async def start_pipeline(
        self,
        project_id: UUID,
        initial_context: dict[str, Any] | None = None,
        start_phase: Phase = Phase.IDEATION,
    ) -> None:
        logger.info("Pipeline start requested", extra={"project_id": str(project_id)})
        self._require_background_persistence()
        request_ctx = self._prepare_pipeline_request_context(force_admin=True)

        # Lock ordering: _state_lock is always acquired before _progress_lock (never reverse).
        # The lock covers the entire check-modify-create cycle to prevent two
        # concurrent callers from both passing the "not running" guard.
        async with self._state_lock:
            if project_id in self._running_pipelines:
                task = self._running_pipelines[project_id]
                if not task.done():
                    raise ValueError(f"Pipeline already running for project {project_id}")

            self._cancelled.discard(project_id)
            self._paused.discard(project_id)
            event = self._resume_events.pop(project_id, None)
            if event:
                event.set()

            # Try to acquire distributed lock before proceeding
            if self._pipeline_lock is not None:
                acquired = await self._pipeline_lock.acquire(project_id)
                if not acquired:
                    raise ValueError(
                        f"Failed to acquire pipeline lock for project {project_id}; "
                        "another instance may be running this pipeline"
                    )
                self._lock_held.add(project_id)

            context = initial_context or {}
            if not context:
                persisted = self._load_bundle_snapshot(project_id)
                if persisted and isinstance(persisted.get("context"), dict):
                    context = persisted["context"]
            actor_user_id = request_ctx.get("user_id")
            context.setdefault(
                "pipeline_actor",
                {
                    "user_id": str(actor_user_id) if actor_user_id else None,
                    "admitted_at": datetime.now(UTC).isoformat(),
                },
            )
            self._set_context(project_id, context)

            # Resolve project settings before persisting any pipeline state.
            # Context-injected preferences from the API route avoid an extra lookup,
            # but direct callers still must resolve a real project.
            preferences = context.get("project_preferences")
            if not isinstance(preferences, dict):
                preferences = context.get("user_preferences")
            if not isinstance(preferences, dict):
                project: dict[str, Any] | None = None
                try:
                    from app.db import get_project_repository

                    repo = get_project_repository()
                    project = await repo.get_by_id(project_id)
                except Exception:
                    logger.warning(
                        "Failed to load project for pipeline preferences",
                        extra={"project_id": str(project_id)},
                        exc_info=True,
                    )
                    project = None

                if project is None:
                    raise ValueError(f"Project not found: {project_id}")

                preferences = (project.get("user_preferences", {}) if project else {}) or {}

            scope = PipelineScope(
                target_stage=preferences.get("target_stage", "assembly"),
                skip_audio=preferences.get("skip_audio", False),
                aspect_ratio=preferences.get("aspect_ratio", "16:9"),
                resolution=preferences.get("target_resolution", "1080p"),
                frame_rate=preferences.get("frame_rate", 24),
                target_duration=preferences.get("target_duration"),
                qc_required=self._effective_qc_required(preferences),
                require_approval=self._effective_require_approval(preferences),
            )
            context["qc_required"] = scope.qc_required
            context["require_approval"] = scope.require_approval
            context["pipeline_scope"] = scope.model_dump()

            status = PipelineStatus(
                current_phase=start_phase,
                status="running",
                started_at=datetime.now(UTC).isoformat(),
                scope=scope,
                current_stage=get_stage_for_phase(start_phase),
            )
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_start")

            async def _run_pipeline_with_context() -> None:
                set_request_context(request_ctx)
                await self._run_pipeline(project_id, context, start_phase)

            task = asyncio.create_task(_run_pipeline_with_context())
            self._track_pipeline_task(project_id, task)

        logger.info(
            "Pipeline asyncio task created for project %s (task=%s)",
            project_id,
            task.get_name(),
        )
        await self._emit_processing_log(
            project_id,
            "info",
            "Pipeline task scheduled",
            {"phase": self._phase_to_name(start_phase)},
        )

    async def resume_pipeline(self, project_id: UUID) -> None:
        logger.info("Pipeline resume requested", extra={"project_id": str(project_id)})
        self._require_background_persistence()
        request_ctx = self._prepare_pipeline_request_context(force_admin=True)

        async with self._state_lock:
            if project_id in self._running_pipelines:
                task = self._running_pipelines[project_id]
                if not task.done():
                    raise ValueError(f"Pipeline already running for project {project_id}")

            status = await self._load_status(project_id)
            if not status:
                raise ValueError(f"No pipeline state found for project {project_id}")

            self._cancelled.discard(project_id)
            self._paused.discard(project_id)
            event = self._resume_events.pop(project_id, None)
            if event:
                event.set()

            # Acquire distributed lock to prevent concurrent pipeline execution
            # across processes (matches start_pipeline lock acquisition).
            if self._pipeline_lock is not None:
                acquired = await self._pipeline_lock.acquire(project_id)
                if not acquired:
                    raise ValueError(
                        f"Failed to acquire pipeline lock for project {project_id}; "
                        "another instance may be running this pipeline"
                    )
                self._lock_held.add(project_id)

            persisted_context = self._load_bundle_context(project_id)
            # Extract context from checkpoint_data if needed (checkpoint_data has nested structure)
            checkpoint_context = (
                status.checkpoint_data.get("context", {}) if status.checkpoint_data else {}
            )
            context = self._context_store.get(project_id) or persisted_context or checkpoint_context
            if not isinstance(context, dict):
                context = {}
            self._set_context(project_id, context)

            start_phase = self._boundary_resume_phase(status) or status.current_phase
            if status.status in {"stage_complete", "scope_reached"}:
                status.checkpoint_data = {}

            status.status = "running"
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_resume")

            async def _run_pipeline_with_context() -> None:
                set_request_context(request_ctx)
                await self._run_pipeline(project_id, context, start_phase)

            task = asyncio.create_task(_run_pipeline_with_context())
            self._track_pipeline_task(project_id, task)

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
            # Create a cleared event so the pipeline loop will wait
            if project_id not in self._resume_events:
                self._resume_events[project_id] = asyncio.Event()
            self._resume_events[project_id].clear()

        status = await self._load_status(project_id)
        if status:
            status.status = "paused"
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

        context: dict[str, Any] = {}
        async with self._state_lock:
            context = self._context_store.get(project_id, {})

            if action == "approve":
                if status.status != "checkpoint":
                    raise ValueError(
                        f"Cannot approve checkpoint: pipeline is in '{status.status}' state, expected 'checkpoint'"
                    )
                context.update(data)
                self._set_context(project_id, context)
                # Advance to next phase before resuming (same logic as "skip")
                next_phase = self._get_next_phase(status.current_phase)
                if next_phase:
                    status.current_phase = next_phase
                self._save_bundle_snapshot(
                    project_id, status, context, reason="checkpoint_approved"
                )

            elif action == "reject":
                context["rejection_data"] = data
                self._set_context(project_id, context)

        if action == "approve":
            await self.resume_pipeline(project_id)

        elif action == "reject":
            # Clean up local files for rejected assets
            rejected_asset_ids = data.get("rejected_asset_ids", [])
            if rejected_asset_ids:
                try:
                    from app.pipeline.cleanup import cleanup_rejected_assets

                    deleted = await cleanup_rejected_assets(str(project_id), rejected_asset_ids)
                    logger.info(
                        "Cleaned up %d files for rejected assets",
                        deleted,
                        extra={"project_id": str(project_id), "asset_ids": rejected_asset_ids},
                    )
                except Exception:
                    logger.warning(
                        "Failed to clean up rejected asset files",
                        extra={"project_id": str(project_id)},
                        exc_info=True,
                    )

            status.retry_count += 1
            if status.retry_count >= self.max_retries:
                status.status = "failed"
                self._apply_status_error(
                    status,
                    error_message="Max retries exceeded after rejection",
                    error_code="CHECKPOINT_MAX_RETRIES",
                    retriable=False,
                )
                self._save_bundle_snapshot(
                    project_id,
                    status,
                    context,
                    reason="checkpoint_rejected_failed",
                )
                await self._emit_pipeline(
                    project_id,
                    PIPELINE_ERROR,
                    {
                        "phase": self._phase_to_name(status.current_phase),
                        "error": status.error_message,
                        "error_code": status.error_code,
                        "failed_stage": status.failed_stage,
                        "retriable": status.retriable,
                    },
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
                self._set_context(project_id, context)
            self._save_bundle_snapshot(project_id, status, context, reason="checkpoint_responded")
            await self.resume_pipeline(project_id)

        elif action == "skip":
            next_phase = self._get_next_phase(status.current_phase)
            if next_phase:
                status.current_phase = next_phase
                self._save_bundle_snapshot(project_id, status, context, reason="checkpoint_skipped")
                await self.resume_pipeline(project_id)
            else:
                status.status = "completed"
                status.completed_at = datetime.now(UTC).isoformat()
                self._save_bundle_snapshot(
                    project_id,
                    status,
                    context,
                    reason="checkpoint_skip_completed",
                )

    async def extend_scope(self, project_id: UUID, new_target_stage: str) -> None:
        """Extend the pipeline's target scope to a later stage."""
        logger.info(
            "Pipeline scope extension requested",
            extra={"project_id": str(project_id), "new_target_stage": new_target_stage},
        )
        status = await self._load_status(project_id)
        if not status:
            raise ValueError(f"No pipeline state found for project {project_id}")

        new_stage = PipelineStage(new_target_stage)
        status.scope.target_stage = new_stage

        # Update context
        context = self._context_store.get(project_id, {})
        scope_data = context.get("pipeline_scope", {})
        scope_data["target_stage"] = new_target_stage
        context["pipeline_scope"] = scope_data
        self._set_context(project_id, context)

        self._save_bundle_snapshot(project_id, status, context, reason="scope_extended")

        # Persist the updated user_preferences to the DB so that if the server
        # restarts the extended scope is not lost.
        try:
            from app.db import get_project_repository

            repo = get_project_repository()
            project = await repo.get_by_id(project_id)
            if project is not None:
                existing_prefs = dict(project.get("user_preferences") or {})
                existing_prefs["target_stage"] = new_target_stage
                await repo.update(project_id, {"user_preferences": existing_prefs})
        except Exception:
            logger.warning(
                "Failed to persist extended scope to DB; in-memory state is authoritative",
                extra={"project_id": str(project_id), "new_target_stage": new_target_stage},
                exc_info=True,
            )

        # If pipeline was paused at scope boundary, resume it
        if status.status in ("scope_reached", "stage_complete"):
            await self.resume_pipeline(project_id)

    async def resume_to_next_stage(self, project_id: UUID) -> None:
        """Resume pipeline after user reviewed a completed stage."""
        logger.info(
            "Pipeline stage continue requested",
            extra={"project_id": str(project_id)},
        )
        status = await self._load_status(project_id)
        if not status:
            raise ValueError(f"No pipeline state found for project {project_id}")

        if status.status not in ("stage_complete", "scope_reached", "paused"):
            raise ValueError(f"Pipeline is not paused at stage boundary (status: {status.status})")

        await self.resume_pipeline(project_id)

    async def get_status(self, project_id: UUID) -> PipelineStatus | None:
        self._evict_stale_contexts()
        return await self._load_status(
            project_id,
            prefer_admin=bool(settings.SUPABASE_SERVICE_KEY),
        )

    async def get_context(self, project_id: UUID) -> dict[str, Any]:
        self._evict_stale_contexts()
        persisted_context = self._load_bundle_context(project_id)
        async with self._state_lock:
            memory_context = self._context_store.get(project_id, {})
            if persisted_context:
                merged_context = self._merge_context_payloads(memory_context, persisted_context)
                self._set_context(project_id, merged_context)
                return merged_context
            return deepcopy(memory_context)

    async def update_context(self, project_id: UUID, context: dict[str, Any]) -> None:
        async with self._state_lock:
            if project_id in self._context_store:
                self._context_store[project_id].update(context)
            else:
                self._set_context(project_id, context)
            snapshot_context = deepcopy(self._context_store.get(project_id, {}))

        status = await self._load_status(project_id)
        if status is not None:
            self._save_bundle_snapshot(
                project_id,
                status,
                snapshot_context,
                reason="context_update",
            )

    def _merge_context_payloads(
        self,
        memory_context: dict[str, Any],
        persisted_context: dict[str, Any],
    ) -> dict[str, Any]:
        merged = persisted_context.copy()
        merged.update(memory_context)

        merged["live_generations"] = self._merge_list_entries(
            persisted_context.get("live_generations"),
            memory_context.get("live_generations"),
            identity_keys=("key", "item_id", "item_name"),
        )
        merged["artifacts"] = self._merge_list_entries(
            persisted_context.get("artifacts"),
            memory_context.get("artifacts"),
            identity_keys=("id", "source_id", "title"),
        )
        merged["pipeline_events"] = self._merge_list_entries(
            persisted_context.get("pipeline_events"),
            memory_context.get("pipeline_events"),
            identity_keys=("type", "revision", "timestamp"),
        )
        merged["audit_log"] = self._merge_list_entries(
            persisted_context.get("audit_log"),
            memory_context.get("audit_log"),
            identity_keys=("id", "phase", "action", "created_at", "timestamp"),
        )
        merged["prompt_versions"] = self._merge_grouped_entries(
            persisted_context.get("prompt_versions"),
            memory_context.get("prompt_versions"),
        )
        merged["generation_attempts"] = self._merge_grouped_entries(
            persisted_context.get("generation_attempts"),
            memory_context.get("generation_attempts"),
        )
        return merged

    @staticmethod
    def _merge_list_entries(
        base: Any,
        overlay: Any,
        *,
        identity_keys: tuple[str, ...],
    ) -> list[dict[str, Any]]:
        merged: list[dict[str, Any]] = []
        seen: set[tuple[str, ...]] = set()
        for source in (base, overlay):
            if not isinstance(source, list):
                continue
            for item in source:
                if not isinstance(item, dict):
                    continue
                identity = tuple(str(item.get(key) or "") for key in identity_keys)
                if identity in seen:
                    continue
                seen.add(identity)
                merged.append(item.copy())
        return merged

    def _merge_grouped_entries(self, base: Any, overlay: Any) -> dict[str, list[dict[str, Any]]]:
        merged: dict[str, list[dict[str, Any]]] = {}
        for source in (base, overlay):
            if not isinstance(source, dict):
                continue
            for key, value in source.items():
                merged[str(key)] = self._merge_list_entries(
                    merged.get(str(key)),
                    value,
                    identity_keys=(
                        "id",
                        "created_at",
                        "version_number",
                        "attempt_number",
                        "prompt_text",
                    ),
                )
        return merged

    async def get_bundle_snapshot(self, project_id: UUID) -> dict[str, Any] | None:
        return self._load_bundle_snapshot(project_id)

    async def get_prompts(self, project_id: UUID) -> list[dict[str, Any]]:
        context = await self.get_context(project_id)
        prompts = context.get("shot_prompts")
        prompt_items = list(prompts) if isinstance(prompts, list) else []
        seen_ids = {
            str(item.get("shot_id") or item.get("id") or "").strip()
            for item in prompt_items
            if isinstance(item, dict)
        }

        try:
            from app.db import get_pipeline_prompt_repository

            repo = get_pipeline_prompt_repository()
            persisted_prompts = await repo.get_by_project(project_id)
            for entry in persisted_prompts:
                prompt_text = str(entry.get("prompt_text") or "").strip()
                if not prompt_text:
                    continue
                entity_id = str(entry.get("entity_id") or entry.get("id") or "").strip()
                entity_type = str(entry.get("entity_type") or "").strip()
                if entity_type == "shot" and entity_id in seen_ids:
                    continue
                metadata = entry.get("metadata") or {}
                prompt_items.append(
                    {
                        "id": entity_id or str(entry.get("id") or ""),
                        "shot_id": entity_id if entity_type == "shot" else "",
                        "prompt": prompt_text,
                        "generation_params": deepcopy(metadata.get("generation_params") or {}),
                        "asset_references": deepcopy(metadata.get("asset_references") or {}),
                        "updated_at": entry.get("created_at"),
                        "prompt_type": entry.get("prompt_type"),
                        "phase": entry.get("phase"),
                        "entity_id": entity_id,
                        "entity_type": entity_type,
                        "editable": entity_type == "shot",
                    }
                )
        except (TypeError, AttributeError, ImportError):
            logger.error(
                "Programming error loading pipeline prompts",
                extra={"project_id": str(project_id)},
                exc_info=True,
            )
            raise
        except Exception:
            logger.warning(
                "Failed to load persisted pipeline prompts",
                extra={"project_id": str(project_id)},
                exc_info=True,
            )

        return prompt_items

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

            previous_prompt = deepcopy(prompt)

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
            await self._record_prompt_version(
                project_id,
                prompt_id=prompt_id,
                prompt_snapshot=previous_prompt,
                change_reason="edited",
                user_feedback=str(updates.get("feedback") or "") or None,
            )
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
                },
                "feedback": feedback,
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

    async def _lock_heartbeat_loop(self, project_id: UUID) -> None:
        """Periodically assert ownership of the distributed pipeline lock.

        Runs as a background task alongside ``_phase_loop`` for the
        duration of a pipeline run.  Wakes up every
        ``LOCK_STALE_SECONDS // 3`` seconds (~100s with the default
        300s stale window) and calls
        ``self._pipeline_lock.assert_owned(project_id)``.  If another
        instance has reclaimed the lock the call raises
        :class:`PipelineLockLost` which propagates out of this coroutine,
        causing the enclosing ``asyncio.wait`` in :meth:`_run_pipeline`
        to cancel the phase-loop task and surface the error through the
        pipeline's normal failure path.

        The loop is a no-op if the orchestrator does not hold the lock
        (``_lock_held`` check) or has no distributed lock configured.
        This makes unit tests that call ``_run_pipeline`` directly
        behave as before — they never spawn a heartbeat task.
        """
        # Local import to avoid top-level cycle with app.pipeline.distributed_lock.
        from app.pipeline.distributed_lock import LOCK_STALE_SECONDS

        # Poll at roughly a third of the stale window so we always have
        # at least two chances to detect takeover before the lock is
        # eligible for reclamation by another instance.  Clamp to a
        # 5-second floor so the loop does not become a busy wait if the
        # stale window is configured unusually small.
        interval = max(LOCK_STALE_SECONDS // 3, 5)
        while True:
            await asyncio.sleep(interval)
            if self._pipeline_lock is None or project_id not in self._lock_held:
                return
            await self._pipeline_lock.assert_owned(project_id)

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
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_bootstrap")

        if status.run_id:
            set_trace_context(status.run_id, project_id)

        # Restore accumulated costs from a persisted bundle when resuming so that
        # cost totals are not reset to zero on every pause/resume cycle.
        persisted_cost_data = context.get("cost_tracker_data")
        if isinstance(persisted_cost_data, dict) and persisted_cost_data.get("entries"):
            cost_tracker = CostTracker.from_dict(persisted_cost_data)
            logger.debug(
                "Restored CostTracker from persisted bundle (total=%.4f)",
                cost_tracker.total,
                extra={"project_id": str(project_id)},
            )
        else:
            cost_tracker = CostTracker()
        self._cost_trackers[project_id] = cost_tracker
        context["cost_tracker"] = cost_tracker

        try:

            async def _phase_loop() -> None:
                nonlocal current_phase, status, context

                while current_phase is not None:
                    if project_id in self._cancelled:
                        status.status = "cancelled"
                        status.completed_at = datetime.now(UTC).isoformat()
                        await self._save_status(project_id, status)
                        return

                    if project_id in self._paused:
                        event = self._resume_events.get(project_id)
                        if event:
                            await event.wait()
                        if project_id in self._cancelled:
                            return

                    # Assert that this instance still owns the distributed
                    # pipeline lock before starting any phase work.  Without
                    # this, a long-running pipeline that stalled past
                    # ``LOCK_STALE_SECONDS`` could have its lock reclaimed by
                    # another instance and then resume executing concurrently
                    # with the new owner (the original P0-1 concern).  A
                    # check between phases is not a continuous heartbeat —
                    # phases can run for minutes — but it guarantees the
                    # pipeline cannot begin a *new* phase without verifying
                    # lock ownership.  PipelineLockLost is a
                    # ``MadnisMediaException`` subclass so the generic
                    # ``except Exception`` handler further down catches it
                    # and routes through the existing failure path.
                    #
                    # Guarded by ``_lock_held`` so unit tests that call
                    # ``_run_pipeline`` directly (bypassing the acquire
                    # path in ``start_pipeline_for_project``) do not trip a
                    # spurious ``PipelineLockLost`` — only real runs that
                    # actually acquired the lock are checked.
                    if self._pipeline_lock is not None and project_id in self._lock_held:
                        await self._pipeline_lock.assert_owned(project_id)

                    phase_name = self._phase_to_name(current_phase)
                    logger.info(
                        "Pipeline phase started",
                        extra={"project_id": str(project_id), "phase": phase_name},
                    )
                    status.current_phase = current_phase
                    status.status = "running"
                    status.phase_progress = 0.0
                    self._clear_status_error(status)
                    phase_window = status.phase_timestamps.get(phase_name, {})
                    phase_window["started_at"] = datetime.now(UTC).isoformat()
                    status.phase_timestamps[phase_name] = phase_window
                    self._save_bundle_snapshot(project_id, status, context, reason="phase_started")
                    await self._log_activity(
                        project_id,
                        event_type="phase_started",
                        category="pipeline",
                        message=f"{phase_name} started",
                        details={"phase": phase_name},
                    )
                    await self._record_phase_audit(
                        project_id,
                        phase=current_phase,
                        action="started",
                        phase_name=phase_name,
                        inputs=context,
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
                        self._apply_status_error(
                            status,
                            error_message=f"Input validation failed for phase {current_phase}",
                            error_code="INPUT_VALIDATION_FAILED",
                            error_type="InputValidationError",
                            failed_stage=phase_name,
                            retriable=False,
                        )
                        phase_window = status.phase_timestamps.get(phase_name, {})
                        phase_window["failed_at"] = datetime.now(UTC).isoformat()
                        status.phase_timestamps[phase_name] = phase_window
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
                        error_payload = self._status_error_payload(result)
                        logger.warning(
                            "Pipeline phase unsuccessful",
                            extra={
                                "project_id": str(project_id),
                                "phase": phase_name,
                                "checkpoint_required": result.checkpoint_required,
                                "error": error_payload["error_message"],
                                "error_code": error_payload["error_code"],
                                "failed_stage": error_payload["failed_stage"],
                            },
                        )
                        if result.checkpoint_required:
                            status.status = "checkpoint"
                            self._apply_status_error(status, **error_payload)
                            status.checkpoint_data = {
                                "phase": current_phase,
                                "context": normalize_bundle_context(context),
                                "result_data": result.data,
                                "error": error_payload["error_message"],
                                "error_code": error_payload["error_code"],
                                "failed_stage": error_payload["failed_stage"],
                                "retriable": error_payload["retriable"],
                            }
                            phase_window = status.phase_timestamps.get(phase_name, {})
                            phase_window["checkpoint_at"] = datetime.now(UTC).isoformat()
                            status.phase_timestamps[phase_name] = phase_window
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
                                    "error": error_payload["error_message"],
                                    "error_code": error_payload["error_code"],
                                    "failed_stage": error_payload["failed_stage"],
                                    "retriable": error_payload["retriable"],
                                },
                            )
                            await self._log_activity(
                                project_id,
                                event_type="checkpoint_reached",
                                category="pipeline",
                                message=f"{phase_name} requires review",
                                details={
                                    "phase": phase_name,
                                    "error": error_payload["error_message"],
                                    "error_code": error_payload["error_code"],
                                },
                            )
                            await self._record_phase_audit(
                                project_id,
                                phase=current_phase,
                                action="checkpoint",
                                phase_name=phase_name,
                                inputs=context,
                                outputs=result.data,
                                error=error_payload["error_message"],
                            )
                            self._paused.add(project_id)
                            await self._emit_processing_log(
                                project_id,
                                "warning",
                                "Checkpoint reached, pipeline paused",
                                {
                                    "phase": phase_name,
                                    "error": error_payload["error_message"],
                                    "error_code": error_payload["error_code"],
                                },
                            )
                            return
                        else:
                            status.status = "failed"
                            self._apply_status_error(status, **error_payload)
                            phase_window = status.phase_timestamps.get(phase_name, {})
                            phase_window["failed_at"] = datetime.now(UTC).isoformat()
                            status.phase_timestamps[phase_name] = phase_window
                            self._save_bundle_snapshot(
                                project_id,
                                status,
                                context,
                                reason="phase_failed",
                            )
                            await self._emit_pipeline(
                                project_id,
                                PIPELINE_ERROR,
                                {
                                    "phase": phase_name,
                                    "error": status.error_message,
                                    "error_code": status.error_code,
                                    "failed_stage": status.failed_stage,
                                    "retriable": status.retriable,
                                },
                            )
                            await self._log_activity(
                                project_id,
                                event_type="phase_failed",
                                category="pipeline",
                                message=f"{phase_name} failed",
                                details={
                                    "phase": phase_name,
                                    "error": status.error_message,
                                    "error_code": status.error_code,
                                },
                            )
                            await self._record_phase_audit(
                                project_id,
                                phase=current_phase,
                                action="failed",
                                phase_name=phase_name,
                                inputs=context,
                                outputs=result.data,
                                error=status.error_message,
                            )
                            return

                    if result.data:
                        safe_result_data = self._json_safe(result.data)
                        context.update(safe_result_data)
                        context = self._normalize_bundle_context(context)
                        self._set_context(project_id, context)
                        await self._persist_project_documents(project_id, safe_result_data)
                        self._save_bundle_snapshot(
                            project_id,
                            status,
                            context,
                            reason="phase_data_persisted",
                        )

                        await self._persist_phase_outputs(
                            project_id, current_phase, safe_result_data
                        )

                        generated_assets: list[dict[str, Any]] = []
                        for asset_group in safe_result_data.get("assets", {}).values():
                            generated_assets.extend(asset_group)
                        generated_assets.extend(safe_result_data.get("frames", []))

                        await asyncio.gather(
                            self._emit_generated_asset_events(project_id, generated_assets),
                            self._emit_video_clip_events(
                                project_id, safe_result_data.get("video_clips", [])
                            ),
                            self._emit_failed_shot_events(
                                project_id, safe_result_data.get("failed_shots", [])
                            ),
                        )

                        await self._log_activity(
                            project_id,
                            event_type="phase_outputs_persisted",
                            category="pipeline",
                            message=f"{phase_name} outputs persisted",
                            details={
                                "phase": phase_name,
                                "assets": len(generated_assets),
                                "clips": len(safe_result_data.get("video_clips", [])),
                                "failed_shots": len(safe_result_data.get("failed_shots", [])),
                            },
                        )

                    status.phase_progress = 1.0
                    status.overall_progress = weighted_overall_progress(current_phase, 1.0)
                    phase_window = status.phase_timestamps.get(phase_name, {})
                    phase_window["completed_at"] = datetime.now(UTC).isoformat()
                    status.phase_timestamps[phase_name] = phase_window
                    self._save_bundle_snapshot(
                        project_id, status, context, reason="phase_completed"
                    )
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
                    await self._record_phase_audit(
                        project_id,
                        phase=current_phase,
                        action="completed",
                        phase_name=phase_name,
                        inputs=context,
                        outputs=safe_result_data if result.data else None,
                    )
                    await self._emit_processing_log(
                        project_id,
                        "info",
                        "Pipeline phase completed",
                        {"phase": phase_name, "overall_progress": status.overall_progress},
                    )

                    # --- Stage-gate boundary detection ---
                    scope_data = context.get("pipeline_scope", {})
                    scope = PipelineScope(**scope_data) if scope_data else PipelineScope()

                    current_stage_val = get_stage_for_phase(current_phase)
                    next_phase_candidate = result.next_phase

                    if next_phase_candidate is not None:
                        next_stage_val = get_stage_for_phase(next_phase_candidate)

                        # Skip audio if user toggled skip_audio
                        if scope.skip_audio and next_phase_candidate == Phase.AUDIO_PRODUCTION:
                            # Mark AUDIO stage as completed since we're skipping it
                            audio_stage = PipelineStage.AUDIO
                            if audio_stage not in status.completed_stages:
                                status.completed_stages.append(audio_stage)
                            # Skip to next phase after audio
                            next_phase_candidate = self._get_next_phase(next_phase_candidate)
                            if next_phase_candidate is not None:
                                next_stage_val = get_stage_for_phase(next_phase_candidate)

                        # Detect stage boundary
                        if current_stage_val != next_stage_val:
                            # Mark completed stage
                            if current_stage_val not in status.completed_stages:
                                status.completed_stages.append(current_stage_val)
                            status.current_stage = next_stage_val

                            # Check if we've reached the target scope
                            if stage_index(next_stage_val) > stage_index(scope.target_stage):
                                self._set_boundary_checkpoint_data(
                                    status,
                                    result.next_phase,
                                    current_stage_val,
                                    next_stage_val,
                                )
                                status.status = "scope_reached"
                                self._save_bundle_snapshot(
                                    project_id,
                                    status,
                                    context,
                                    reason="scope_reached",
                                )
                                next_stage_name = next_stage_val.value if next_stage_val else None
                                await emit_scope_reached(
                                    str(project_id),
                                    completed_stage=current_stage_val.value,
                                    next_stage=next_stage_name,
                                    message=f"Pipeline reached target scope: {scope.target_stage.value}",
                                )
                                await self._emit_processing_log(
                                    project_id,
                                    "info",
                                    "Scope reached - pipeline paused",
                                    {
                                        "completed_stage": current_stage_val.value,
                                        "target_stage": scope.target_stage.value,
                                    },
                                )
                                self._paused.add(project_id)
                                return

                            # Auto-pause at stage boundary for user review unless approvals are disabled
                            self._set_boundary_checkpoint_data(
                                status,
                                result.next_phase,
                                current_stage_val,
                                next_stage_val,
                            )
                            status.status = "stage_complete"
                            self._save_bundle_snapshot(
                                project_id,
                                status,
                                context,
                                reason="stage_complete",
                            )
                            next_stage_name = next_stage_val.value if next_stage_val else None
                            can_continue = (
                                stage_index(next_stage_val) <= stage_index(scope.target_stage)
                                if next_stage_val
                                else False
                            )
                            await emit_stage_complete(
                                str(project_id),
                                completed_stage=current_stage_val.value,
                                next_stage=next_stage_name,
                                can_continue=can_continue,
                                summary=f"Stage '{current_stage_val.value}' completed",
                            )
                            await self._emit_processing_log(
                                project_id,
                                "info",
                                "Stage complete - awaiting user review",
                                {
                                    "completed_stage": current_stage_val.value,
                                    "next_stage": next_stage_name,
                                },
                            )
                            self._paused.add(project_id)
                            return

                    if result.checkpoint_required:
                        status.status = "checkpoint"
                        status.checkpoint_data = {
                            "phase": current_phase,
                            "context": normalize_bundle_context(context),
                        }
                        phase_window = status.phase_timestamps.get(phase_name, {})
                        phase_window["checkpoint_at"] = datetime.now(UTC).isoformat()
                        status.phase_timestamps[phase_name] = phase_window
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
                        await self._record_phase_audit(
                            project_id,
                            phase=current_phase,
                            action="checkpoint",
                            phase_name=phase_name,
                            inputs=context,
                            outputs=result.data,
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
                await self._record_phase_audit(
                    project_id,
                    phase=status.current_phase,
                    action="completed",
                    phase_name=self._phase_to_name(status.current_phase),
                    inputs=context,
                    outputs={"pipeline_status": status.model_dump(mode="json")},
                )
                await self._emit_processing_log(
                    project_id,
                    "info",
                    "Pipeline completed successfully",
                    {"overall_progress": status.overall_progress},
                )

            # Run the phase loop alongside a background heartbeat task
            # that periodically asserts distributed-lock ownership during
            # long-running phases.  Without this, a phase that runs longer
            # than LOCK_STALE_SECONDS could have its lock reclaimed by
            # another instance and this worker would continue executing —
            # the exact concurrent-execution risk P0-1 was filed for.  The
            # heartbeat task is only spawned if the orchestrator actually
            # holds the lock (tests that bypass acquire skip it).
            phase_task = asyncio.create_task(_phase_loop())
            heartbeat_task: asyncio.Task | None = None
            if self._pipeline_lock is not None and project_id in self._lock_held:
                heartbeat_task = asyncio.create_task(self._lock_heartbeat_loop(project_id))

            try:
                tasks_to_wait: list[asyncio.Task] = [phase_task]
                if heartbeat_task is not None:
                    tasks_to_wait.append(heartbeat_task)

                done, pending = await asyncio.wait(
                    tasks_to_wait,
                    return_when=asyncio.FIRST_COMPLETED,
                    timeout=settings.PIPELINE_OVERALL_TIMEOUT,
                )

                if not done:
                    # Nothing finished → overall timeout.  Cancel both
                    # tasks and raise to the outer TimeoutError handler.
                    for task in tasks_to_wait:
                        task.cancel()
                    for task in tasks_to_wait:
                        try:
                            await task
                        except (asyncio.CancelledError, Exception):
                            pass
                    raise asyncio.TimeoutError()

                # Cancel whichever tasks are still pending — typically the
                # heartbeat task after the phase loop completes normally,
                # or the phase task after the heartbeat raises
                # PipelineLockLost.
                for task in pending:
                    task.cancel()
                    try:
                        await task
                    except (asyncio.CancelledError, Exception):
                        pass

                # Re-raise the first exception from any completed task
                # so the surrounding error-handling path reacts.  The
                # heartbeat raising PipelineLockLost routes here, and
                # the phase loop's own exceptions route here unchanged.
                for task in done:
                    exc = task.exception()
                    if exc is not None:
                        raise exc
            finally:
                # Defensive: guarantee BOTH the phase task and the
                # heartbeat task are cancelled on every exit path,
                # including when ``_run_pipeline`` itself is cancelled
                # externally (user cancel, shutdown, timeout re-raised
                # from outside).  Without cancelling ``phase_task``, a
                # cancelled ``_run_pipeline`` would leak the phase loop
                # into the background where it would continue executing
                # and writing state long after the orchestrator thinks
                # the pipeline has stopped — exactly the kind of
                # concurrent execution P0-1 exists to prevent.
                for task in (phase_task, heartbeat_task):
                    if task is not None and not task.done():
                        task.cancel()
                        try:
                            await task
                        except (asyncio.CancelledError, Exception):
                            pass

        except asyncio.TimeoutError:
            logger.error(
                "Pipeline overall timeout exceeded",
                extra={
                    "project_id": str(project_id),
                    "phase": self._phase_to_name(status.current_phase),
                    "timeout": settings.PIPELINE_OVERALL_TIMEOUT,
                },
            )
            status.status = "failed"
            self._apply_status_error(
                status,
                error_message="Pipeline exceeded maximum execution time",
                error_code="PIPELINE_TIMEOUT",
                error_type="TimeoutError",
                failed_stage=self._phase_to_name(status.current_phase),
                retriable=True,
            )
            phase_name = self._phase_to_name(status.current_phase)
            phase_window = status.phase_timestamps.get(phase_name, {})
            phase_window["failed_at"] = datetime.now(UTC).isoformat()
            status.phase_timestamps[phase_name] = phase_window
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_timeout")
            await self._emit_pipeline(
                project_id,
                PIPELINE_ERROR,
                {
                    "phase": phase_name,
                    "error": status.error_message,
                    "error_code": status.error_code,
                    "failed_stage": status.failed_stage,
                    "retriable": status.retriable,
                },
            )
            await self._log_activity(
                project_id,
                event_type="pipeline_timeout",
                category="pipeline",
                message="Pipeline exceeded maximum execution time",
                details={
                    "phase": phase_name,
                    "timeout": settings.PIPELINE_OVERALL_TIMEOUT,
                },
            )
            await self._record_phase_audit(
                project_id,
                phase=status.current_phase,
                action="timeout",
                phase_name=phase_name,
                inputs=context,
                error="Pipeline exceeded maximum execution time",
            )
            await self._emit_processing_log(
                project_id,
                "error",
                "Pipeline overall timeout exceeded",
                {
                    "phase": phase_name,
                    "timeout": settings.PIPELINE_OVERALL_TIMEOUT,
                    "error_code": "PIPELINE_TIMEOUT",
                },
            )
        except asyncio.CancelledError:
            _user_cancelled = project_id in self._cancelled
            status.status = "cancelled"
            status.completed_at = datetime.now(UTC).isoformat()
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_cancelled")
            await self._log_activity(
                project_id,
                event_type="pipeline_cancelled",
                category="pipeline",
                message="Pipeline cancelled",
                details={"phase": self._phase_to_name(status.current_phase)},
            )
            await self._record_phase_audit(
                project_id,
                phase=status.current_phase,
                action="cancelled",
                phase_name=self._phase_to_name(status.current_phase),
                inputs=context,
            )
            await self._emit_processing_log(
                project_id,
                "warning",
                "Pipeline cancelled",
                {"phase": self._phase_to_name(status.current_phase)},
            )
            # Only release distributed lock for user-initiated cancellation.
            # Internal task cancellation (e.g. worker crash) should keep the
            # lock held so a subsequent recovery attempt doesn't race with a
            # partially torn-down pipeline.
            if _user_cancelled:
                await self._release_pipeline_lock(project_id)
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
            self._apply_status_error(
                status,
                error_message=str(e) or "Pipeline execution failed",
                error_code=getattr(e, "error_code", "PIPELINE_EXCEPTION"),
                error_type=getattr(e, "error_type", type(e).__name__),
                failed_stage=getattr(e, "failed_stage", self._phase_to_name(status.current_phase)),
                retriable=bool(getattr(e, "retriable", False)),
            )
            phase_name = self._phase_to_name(status.current_phase)
            phase_window = status.phase_timestamps.get(phase_name, {})
            phase_window["failed_at"] = datetime.now(UTC).isoformat()
            status.phase_timestamps[phase_name] = phase_window
            self._save_bundle_snapshot(project_id, status, context, reason="pipeline_exception")
            await self._emit_pipeline(
                project_id,
                PIPELINE_ERROR,
                {
                    "phase": phase_name,
                    "error": status.error_message,
                    "error_code": status.error_code,
                    "failed_stage": status.failed_stage,
                    "retriable": status.retriable,
                },
            )
            await self._log_activity(
                project_id,
                event_type="pipeline_failed",
                category="pipeline",
                message="Pipeline failed",
                details={
                    "phase": phase_name,
                    "error": status.error_message,
                    "error_code": status.error_code,
                },
            )
            await self._record_phase_audit(
                project_id,
                phase=status.current_phase,
                action="failed",
                phase_name=phase_name,
                inputs=context,
                error=status.error_message,
            )
            await self._emit_processing_log(
                project_id,
                "error",
                "Pipeline execution failed",
                {
                    "phase": phase_name,
                    "error": status.error_message,
                    "error_code": status.error_code,
                },
            )
        finally:
            clear_trace_context()
            # Release distributed lock for terminal states that are NOT
            # internal cancellations (those are handled in the CancelledError
            # handler above).  Timeout, exception, and successful completion
            # all release the lock.
            if status.status in {"completed", "failed"}:
                await self._release_pipeline_lock(project_id)
            if status.status in {"completed", "failed", "cancelled"}:
                await self._cleanup_terminal_pipeline_state(project_id)

    async def _execute_with_retry(
        self,
        handler: PhaseHandler,
        project_id: UUID,
        context: dict[str, Any],
        phase_name: str,
    ) -> PhaseResult:
        status = await self._load_status(project_id)
        retry_count = status.retry_count if status else 0
        last_error_message = "Max retries exceeded"
        last_error_code = "PIPELINE_EXCEPTION"
        last_error_type = "Exception"
        last_failed_stage = phase_name
        last_retriable = False

        while retry_count <= self.max_retries:
            try:
                result = await handler.execute(project_id, context)

                if result.success:
                    if status:
                        status.retry_count = 0
                        self._clear_status_error(status)
                        await self._save_status(project_id, status)
                    return result

                # Retry logical failures when the handler signals retriable
                if result.retriable and retry_count < self.max_retries:
                    retry_count += 1
                    logger.warning(
                        "Pipeline phase returned retriable failure, retrying",
                        extra={
                            "project_id": str(project_id),
                            "phase": phase_name,
                            "attempt": retry_count,
                            "error": result.error_message or result.error,
                        },
                    )
                    delay = min(self.retry_base_delay * (2**retry_count), self.retry_max_delay) * (
                        0.5 + random.random()
                    )
                    await asyncio.sleep(delay)
                    continue

                return result

            except Exception as e:
                retry_count += 1
                last_error_message = str(e) or (
                    f"{phase_name} timed out"
                    if isinstance(e, asyncio.TimeoutError)
                    else f"{phase_name} failed"
                )
                last_error_code = getattr(e, "error_code", None) or (
                    "TIMEOUT" if isinstance(e, asyncio.TimeoutError) else "PIPELINE_EXCEPTION"
                )
                last_error_type = getattr(e, "error_type", type(e).__name__)
                last_failed_stage = getattr(e, "failed_stage", phase_name)
                last_retriable = bool(
                    getattr(e, "retriable", not isinstance(e, PhaseExecutionError))
                )
                logger.exception(
                    "Pipeline phase raised exception",
                    extra={
                        "project_id": str(project_id),
                        "phase": phase_name,
                        "attempt": retry_count,
                        "error_code": last_error_code,
                        "failed_stage": last_failed_stage,
                    },
                )
                if status:
                    status.retry_count = retry_count
                    self._apply_status_error(
                        status,
                        error_message=last_error_message,
                        error_code=last_error_code,
                        error_type=last_error_type,
                        failed_stage=last_failed_stage,
                        retriable=last_retriable,
                    )
                    status.retry_history.append(
                        {
                            "phase": phase_name,
                            "attempt": retry_count,
                            "error": last_error_message,
                            "error_code": last_error_code,
                            "failed_stage": last_failed_stage,
                            "timestamp": datetime.now(UTC).isoformat(),
                        }
                    )
                    await self._save_status(project_id, status)

                if retry_count > self.max_retries:
                    return PhaseResult(
                        success=False,
                        phase=status.current_phase if status else Phase.IDEATION,
                        error=last_error_message,
                        error_message=last_error_message,
                        error_code=last_error_code,
                        error_type=last_error_type,
                        failed_stage=last_failed_stage,
                        retriable=False,
                        checkpoint_required=False,
                    )

                delay = min(
                    self.retry_base_delay * (2**retry_count),
                    self.retry_max_delay,
                ) * (0.5 + random.random())
                await self._emit_pipeline(
                    project_id,
                    PIPELINE_ERROR,
                    {
                        "phase": phase_name,
                        "error": last_error_message,
                        "error_code": last_error_code,
                        "failed_stage": last_failed_stage,
                        "retriable": last_retriable,
                        "attempt": retry_count,
                        "delay_seconds": delay,
                    },
                )
                await self._emit_processing_log(
                    project_id,
                    "error",
                    "Phase execution threw exception, retry scheduled",
                    {
                        "phase": phase_name,
                        "attempt": retry_count,
                        "delay_seconds": delay,
                        "error": last_error_message,
                        "error_code": last_error_code,
                    },
                )
                await asyncio.sleep(delay)

        return PhaseResult(
            success=False,
            phase=status.current_phase if status else Phase.IDEATION,
            error=last_error_message,
            error_message=last_error_message,
            error_code=last_error_code,
            error_type=last_error_type,
            failed_stage=last_failed_stage,
            retriable=False,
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
        return normalize_bundle_context(context)

    @staticmethod
    def _json_safe(value: Any) -> Any:
        return jsonable_encoder(value)

    async def _project_exists(self, project_id: UUID) -> bool:
        try:
            self._prepare_pipeline_request_context(force_admin=True)
            return await self._persistence_gateway.project_exists(project_id)
        except Exception:
            logger.warning(
                "Could not validate project existence, proceeding anyway",
                extra={"project_id": str(project_id)},
                exc_info=True,
            )
            # Default to True — if repo is unavailable we don't block
            return True

    async def project_exists(self, project_id: UUID) -> bool:
        return await self._project_exists(project_id)

    @staticmethod
    def _compute_status_hash(status: PipelineStatus) -> str:
        """Compute a SHA-256 hash of the serialized status, excluding the status_hash field itself."""
        status_dict = status.model_dump(mode="json")
        status_dict.pop("status_hash", None)
        serialized = json.dumps(status_dict, default=str, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def _save_bundle_snapshot(
        self,
        project_id: UUID,
        status: PipelineStatus,
        context: dict[str, Any],
        *,
        reason: str,
    ) -> None:
        self._stamp_status_for_persistence(status)
        # Compute and attach status_hash before serializing
        status.status_hash = self._compute_status_hash(status)
        payload = build_bundle_snapshot_payload(status=status, context=context)
        normalized_context = payload["context"]
        snapshot_status = payload["status"]

        async def _persist() -> None:
            try:
                async with self._persistence_semaphore:
                    # Bundle written FIRST (atomic filesystem) — authoritative on crash.
                    await self._bundle_store.save_async(
                        project_id,
                        status=snapshot_status,
                        context=normalized_context,
                        reason=reason,
                    )
                    # Supabase updated SECOND — if this fails, startup recovery
                    # will detect the divergence via status_hash and sync from bundle.
                    await self._save_status(project_id, status)
            except Exception:
                if "snapshot_write_failed" not in status.degraded_reasons:
                    status.degraded_reasons.append("snapshot_write_failed")
                logger.exception(
                    "Failed to save pipeline bundle snapshot",
                    extra={"project_id": str(project_id), "reason": reason},
                )

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # No event loop — persist to disk synchronously only.
            # Skipping async _save_status here is safe because the bundle
            # store write already captures the status on disk; the DB will
            # be updated on the next async save opportunity.
            try:
                self._bundle_store.save(
                    project_id,
                    status=snapshot_status,
                    context=normalized_context,
                    reason=reason,
                )
            except Exception:
                if "snapshot_write_failed" not in status.degraded_reasons:
                    status.degraded_reasons.append("snapshot_write_failed")
                logger.exception(
                    "Failed to save pipeline bundle snapshot (sync fallback)",
                    extra={"project_id": str(project_id), "reason": reason},
                )
            return

        loop.create_task(_persist())

    async def _apply_context_snapshot_update(
        self,
        project_id: UUID,
        next_context: dict[str, Any],
        *,
        reason: str,
    ) -> PipelineStatus | None:
        self._set_context(project_id, next_context)
        try:
            status = await self._load_status(project_id)
        except Exception:
            logger.warning(
                "Skipping bundle snapshot update due to status load failure",
                extra={"project_id": str(project_id), "reason": reason},
                exc_info=True,
            )
            return None
        if status is not None:
            self._save_bundle_snapshot(project_id, status, next_context, reason=reason)
        return status

    @staticmethod
    def _phase_to_name(phase: Phase) -> str:
        return phase.name.lower()

    async def _mark_degraded_reason(self, project_id: UUID, reason: str) -> None:
        try:
            status = await self._load_status(project_id)
        except Exception:
            logger.warning(
                "Skipping degraded reason update due to status load failure",
                extra={"project_id": str(project_id), "reason": reason},
                exc_info=True,
            )
            return

        if status is not None and reason not in status.degraded_reasons:
            status.degraded_reasons.append(reason)

    async def _emit_pipeline(
        self, project_id: UUID, event_type: str, payload: dict[str, Any]
    ) -> None:
        try:
            status = await self._load_status(
                project_id,
                prefer_admin=bool(settings.SUPABASE_SERVICE_KEY),
            )
        except Exception:
            logger.warning(
                "Continuing websocket emit without status metadata due to load failure",
                extra={"project_id": str(project_id), "event_type": event_type},
                exc_info=True,
            )
            status = None
        enriched_payload = dict(payload)
        if status is not None:
            enriched_payload.setdefault("revision", status.status_revision)
            if status.error_code:
                enriched_payload.setdefault("error_code", status.error_code)
            if status.failed_stage:
                enriched_payload.setdefault("failed_stage", status.failed_stage)
            enriched_payload.setdefault("retriable", status.retriable)
        try:
            await emit_pipeline_event(str(project_id), event_type, enriched_payload)
            if event_type in {
                PIPELINE_ERROR,
                CHECKPOINT_REACHED,
                "stage_complete",
                "scope_reached",
            }:
                await self._record_pipeline_event(project_id, event_type, enriched_payload)
        except Exception:
            logger.warning(
                "Failed to emit pipeline websocket event",
                extra={"project_id": str(project_id), "event_type": event_type},
                exc_info=True,
            )
            if status is not None and "ws_emit_failed" not in status.degraded_reasons:
                status.degraded_reasons.append("ws_emit_failed")

    async def _record_pipeline_event(
        self,
        project_id: UUID,
        event_type: str,
        payload: dict[str, Any],
    ) -> None:
        current_context = await self.get_context(project_id)
        pipeline_events = list(current_context.get("pipeline_events") or [])
        pipeline_events.append(
            {
                "type": event_type,
                "timestamp": datetime.now(UTC).isoformat(),
                "revision": payload.get("revision"),
                "payload": payload,
            }
        )
        current_context["pipeline_events"] = pipeline_events[-200:]
        await self._apply_context_snapshot_update(
            project_id,
            current_context,
            reason=f"pipeline_event:{event_type}",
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
            logger.warning(
                "Failed to emit processing log websocket event",
                extra={"project_id": str(project_id), "log_message": message},
                exc_info=True,
            )

    async def _emit_generated_asset_events(
        self,
        project_id: UUID,
        assets: list[dict[str, Any]],
    ) -> None:
        async def emit_for_asset(asset: dict[str, Any]) -> None:
            try:
                asset_id = str(asset.get("id") or asset.get("shot_id") or "")
                await emit_asset_event(
                    str(project_id),
                    asset_id,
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
                        asset_id,
                        ASSET_QC_RESULT,
                        {
                            "asset_type": asset.get("type"),
                            "qc_score": qc_score,
                            "passed": (asset.get("metadata") or {}).get("qc_passed", True),
                            "issues": (asset.get("metadata") or {}).get("qc_issues", []),
                        },
                    )
            except Exception:
                logger.debug("Failed to emit asset event", exc_info=True)
                return

        if assets:
            await asyncio.gather(*(emit_for_asset(asset) for asset in assets))

    async def _emit_video_clip_events(
        self,
        project_id: UUID,
        clips: list[dict[str, Any]],
    ) -> None:
        async def emit_for_clip(clip: dict[str, Any]) -> None:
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
                logger.debug("Failed to emit video clip event", exc_info=True)
                return

        if clips:
            await asyncio.gather(*(emit_for_clip(clip) for clip in clips))

    async def _emit_failed_shot_events(
        self,
        project_id: UUID,
        failed_shots: list[dict[str, Any]],
    ) -> None:
        async def emit_for_failed_shot(failed_shot: dict[str, Any]) -> None:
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
                logger.debug("Failed to emit failed shot event", exc_info=True)
                return

        if failed_shots:
            await asyncio.gather(*(emit_for_failed_shot(item) for item in failed_shots))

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
                except (ValueError, TypeError):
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
            except (ValueError, TypeError, AttributeError):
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
        cost_tracker = self._cost_trackers.get(project_id)
        if cost_tracker is not None:
            total_cost = cost_tracker.total or self._estimate_total_cost(context)
            summary = cost_tracker.summary()
            context["cost_tracker_data"] = cost_tracker.to_dict()
        else:
            total_cost = self._estimate_total_cost(context)
            summary = {"total": total_cost, "by_phase": {}, "by_provider": {}, "entry_count": 0}

        if status is not None:
            status.last_cost_estimate = total_cost
            await self._save_status(project_id, status)

        phase_name = self._phase_to_name(status.current_phase) if status else ""
        await self._emit_pipeline(
            project_id,
            COST_UPDATED,
            {
                "total": total_cost,
                "phase": phase_name,
                "summary": summary,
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
            tasks: list[asyncio.Task[None]] = []
            if data.get("shot_prompts"):
                tasks.append(
                    asyncio.create_task(
                        self._persist_shot_prompts(project_id, data["shot_prompts"])
                    )
                )

            if data.get("assets"):
                tasks.append(
                    asyncio.create_task(
                        self._persist_assets(
                            project_id,
                            data["assets"],
                            status="pending",
                            phase=phase,
                        )
                    )
                )

            if data.get("frames"):
                tasks.append(
                    asyncio.create_task(
                        self._persist_frames(project_id, data["frames"], phase=phase)
                    )
                )

            if data.get("video_clips"):
                tasks.append(
                    asyncio.create_task(
                        self._persist_video_clips(project_id, data["video_clips"], phase=phase)
                    )
                )

            if data.get("audio_assets"):
                tasks.append(
                    asyncio.create_task(
                        self._persist_audio_assets(project_id, data["audio_assets"], phase=phase)
                    )
                )

            if data.get("failed_shots"):
                tasks.append(
                    asyncio.create_task(
                        self._persist_failed_shots(project_id, data["failed_shots"], phase=phase)
                    )
                )

            if phase == Phase.ASSEMBLY_EXPORT:
                for export_key in ("assembled_video", "color_graded_video", "final_export"):
                    if data.get(export_key):
                        await self._record_generation_attempt(
                            project_id,
                            target_key=export_key,
                            shot_id=None,
                            status="complete",
                            prompt_text=None,
                            full_prompt=None,
                            generation_params={},
                            asset_payload=data[export_key],
                        )

            if phase == Phase.ASSEMBLY_EXPORT and data.get("final_export"):
                tasks.append(
                    asyncio.create_task(self._persist_export(project_id, data["final_export"]))
                )
            if tasks:
                await asyncio.gather(*tasks)
        except Exception:
            logger.warning(
                "Failed to persist phase outputs — pipeline will continue in degraded mode",
                extra={"project_id": str(project_id), "phase": self._phase_to_name(phase)},
                exc_info=True,
            )
            await self._mark_degraded_reason(project_id, "phase_outputs_persist_failed")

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
        processed_lock = asyncio.Lock()

        async def persist_entry(group_name: str, entry: dict[str, Any]) -> None:
            nonlocal processed
            async with self._persistence_semaphore:
                stored_asset = await self._upsert_asset(
                    asset_repo,
                    project_id,
                    entry,
                    status=status,
                )
                await self._record_pipeline_prompt(
                    project_id,
                    phase=self._phase_to_name(phase),
                    prompt_type=str(entry.get("type") or group_name or "asset"),
                    prompt_text=str(
                        (entry.get("metadata") or {}).get("prompt") or entry.get("prompt") or ""
                    ),
                    entity_id=str(
                        (stored_asset or {}).get("id")
                        or entry.get("id")
                        or entry.get("shot_id")
                        or ""
                    ),
                    entity_type="asset",
                    metadata={
                        "asset_type": entry.get("type"),
                        "shot_id": entry.get("shot_id"),
                        "character_id": entry.get("character_id"),
                        "location_id": entry.get("location_id"),
                        "generation_params": deepcopy(
                            (entry.get("metadata") or {}).get("generation_params") or {}
                        ),
                    },
                )
                await self._record_generation_attempt(
                    project_id,
                    target_key=str((stored_asset or {}).get("id") or entry.get("id") or ""),
                    shot_id=str(entry.get("shot_id") or ""),
                    status=status,
                    prompt_text=str(
                        (entry.get("metadata") or {}).get("prompt") or entry.get("prompt") or ""
                    )
                    or None,
                    full_prompt=str(
                        (entry.get("metadata") or {}).get("prompt") or entry.get("prompt") or ""
                    )
                    or None,
                    generation_params=(entry.get("metadata") or {}).get("generation_params") or {},
                    asset_payload=entry,
                    asset_id=self._coerce_uuid((stored_asset or {}).get("id")),
                )
                async with processed_lock:
                    processed += 1
                    current_processed = processed
                await self._update_runtime_progress(
                    project_id, phase, current_processed, total_items
                )

        tasks = [
            asyncio.create_task(persist_entry(group_name, entry))
            for group_name, group in assets.items()
            for entry in group
        ]
        if tasks:
            await asyncio.gather(*tasks)

    async def _persist_shot_prompts(
        self,
        project_id: UUID,
        shot_prompts: list[dict[str, Any]],
    ) -> None:
        async def persist_prompt(index: int, prompt: dict[str, Any]) -> None:
            shot_id = str(prompt.get("shot_id") or prompt.get("id") or "")
            if not shot_id:
                return
            async with self._persistence_semaphore:
                await self._upsert_shot(
                    project_id,
                    shot_id=shot_id,
                    shot_type=prompt.get("shot_type"),
                    duration=float(prompt.get("duration") or 0),
                    status="pending",
                    order_index=index,
                    action_description=prompt.get("prompt"),
                    shot_prompt=prompt.get("prompt"),
                )
                await self._record_prompt_version(
                    project_id,
                    prompt_id=shot_id,
                    prompt_snapshot=prompt,
                    change_reason="generated",
                )
                await self._record_pipeline_prompt(
                    project_id,
                    phase="shot_prompt_building",
                    prompt_type="shot",
                    prompt_text=str(prompt.get("prompt") or ""),
                    entity_id=shot_id,
                    entity_type="shot",
                    metadata={
                        "shot_type": prompt.get("shot_type"),
                        "duration": prompt.get("duration"),
                        "generation_params": deepcopy(prompt.get("generation_params") or {}),
                        "asset_references": deepcopy(prompt.get("asset_references") or {}),
                    },
                )

        tasks = [
            asyncio.create_task(persist_prompt(index, prompt))
            for index, prompt in enumerate(shot_prompts)
        ]
        if tasks:
            await asyncio.gather(*tasks)

    async def _persist_frames(
        self,
        project_id: UUID,
        frames: list[dict[str, Any]],
        phase: Phase,
    ) -> None:
        from app.db import get_asset_repository

        asset_repo = get_asset_repository()
        total_items = max(len(frames), 1)
        processed = 0
        processed_lock = asyncio.Lock()

        async def persist_frame(index: int, frame: dict[str, Any]) -> None:
            nonlocal processed
            frame_copy = {
                **frame,
                "id": f"start_frame:{frame.get('shot_id')}",
            }
            async with self._persistence_semaphore:
                stored_asset = await self._upsert_asset(
                    asset_repo, project_id, frame_copy, status="complete"
                )
                await self._upsert_shot(
                    project_id,
                    shot_id=str(frame.get("shot_id") or ""),
                    shot_type=(frame.get("metadata") or {}).get("shot_type"),
                    duration=float((frame.get("metadata") or {}).get("duration") or 0),
                    status="generating",
                    order_index=index,
                    action_description=frame.get("prompt"),
                    shot_prompt=frame.get("prompt"),
                    frame_generation_prompt=(frame.get("metadata") or {}).get("generation_prompt")
                    or frame.get("prompt"),
                    start_frame_id=(stored_asset or {}).get("id"),
                    file_url=frame.get("url"),
                    thumbnail_url=frame.get("url"),
                )
                await self._record_generation_attempt(
                    project_id,
                    target_key=str((stored_asset or {}).get("id") or frame_copy.get("id") or ""),
                    shot_id=str(frame.get("shot_id") or ""),
                    status="complete",
                    prompt_text=str(frame.get("prompt") or "") or None,
                    full_prompt=str(
                        (frame.get("metadata") or {}).get("generation_prompt")
                        or frame.get("prompt")
                        or ""
                    )
                    or None,
                    generation_params=(frame.get("metadata") or {}).get("generation_params") or {},
                    asset_payload=frame,
                    asset_id=self._coerce_uuid((stored_asset or {}).get("id")),
                )
                await self._record_pipeline_prompt(
                    project_id,
                    phase=self._phase_to_name(phase),
                    prompt_type="frame",
                    prompt_text=str(
                        (frame.get("metadata") or {}).get("generation_prompt")
                        or frame.get("prompt")
                        or ""
                    ),
                    entity_id=str(frame.get("shot_id") or (stored_asset or {}).get("id") or ""),
                    entity_type="shot",
                    metadata={
                        "asset_id": (stored_asset or {}).get("id"),
                        "shot_type": (frame.get("metadata") or {}).get("shot_type"),
                        "output_url": frame.get("url"),
                        "generation_params": deepcopy(
                            (frame.get("metadata") or {}).get("generation_params") or {}
                        ),
                    },
                )
                async with processed_lock:
                    processed += 1
                    current_processed = processed
                await self._update_runtime_progress(
                    project_id, phase, current_processed, total_items
                )

        tasks = [
            asyncio.create_task(persist_frame(index, frame)) for index, frame in enumerate(frames)
        ]
        if tasks:
            await asyncio.gather(*tasks)

    async def _persist_video_clips(
        self,
        project_id: UUID,
        clips: list[dict[str, Any]],
        phase: Phase,
    ) -> None:
        from app.db import get_asset_repository

        asset_repo = get_asset_repository()
        total_items = max(len(clips), 1)
        processed = 0
        processed_lock = asyncio.Lock()

        async def persist_clip(index: int, clip: dict[str, Any]) -> None:
            nonlocal processed
            clip_copy = {
                **clip,
                "id": f"video_clip:{clip.get('shot_id')}",
            }
            async with self._persistence_semaphore:
                stored_asset = await self._upsert_asset(
                    asset_repo, project_id, clip_copy, status="complete"
                )
                await self._upsert_shot(
                    project_id,
                    shot_id=str(clip.get("shot_id") or ""),
                    shot_type=(clip.get("metadata") or {}).get("shot_type"),
                    duration=float(clip.get("duration") or 0),
                    status="complete",
                    order_index=index,
                    animation_prompt=clip.get("prompt"),
                    video_clip_id=(stored_asset or {}).get("id"),
                    file_url=clip.get("url"),
                    thumbnail_url=clip.get("start_frame_url"),
                )
                await self._record_generation_attempt(
                    project_id,
                    target_key=str((stored_asset or {}).get("id") or clip_copy.get("id") or ""),
                    shot_id=str(clip.get("shot_id") or ""),
                    status="complete",
                    prompt_text=str(clip.get("prompt") or "") or None,
                    full_prompt=str(clip.get("prompt") or "") or None,
                    generation_params=(clip.get("metadata") or {}).get("generation_params") or {},
                    asset_payload=clip,
                    asset_id=self._coerce_uuid((stored_asset or {}).get("id")),
                )
                await self._record_pipeline_prompt(
                    project_id,
                    phase=self._phase_to_name(phase),
                    prompt_type="video",
                    prompt_text=str(clip.get("prompt") or ""),
                    entity_id=str(clip.get("shot_id") or (stored_asset or {}).get("id") or ""),
                    entity_type="shot",
                    metadata={
                        "asset_id": (stored_asset or {}).get("id"),
                        "output_url": clip.get("url"),
                        "thumbnail_url": clip.get("start_frame_url"),
                        "generation_params": deepcopy(
                            (clip.get("metadata") or {}).get("generation_params") or {}
                        ),
                    },
                )
                async with processed_lock:
                    processed += 1
                    current_processed = processed
                await self._update_runtime_progress(
                    project_id, phase, current_processed, total_items
                )

        tasks = [asyncio.create_task(persist_clip(index, clip)) for index, clip in enumerate(clips)]
        if tasks:
            await asyncio.gather(*tasks)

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
        processed_lock = asyncio.Lock()

        async def persist_track(group_name: str, index: int, track: dict[str, Any]) -> None:
            nonlocal processed
            track_copy = {
                **track,
                "id": f"audio:{group_name}:{track.get('shot_id', 'global')}:{index + 1}",
            }
            async with self._persistence_semaphore:
                stored_asset = await self._upsert_asset(
                    asset_repo, project_id, track_copy, status="complete"
                )
                await self._record_generation_attempt(
                    project_id,
                    target_key=str((stored_asset or {}).get("id") or track_copy.get("id") or ""),
                    shot_id=str(track.get("shot_id") or ""),
                    status="complete",
                    prompt_text=str(track.get("text") or track.get("description") or "") or None,
                    full_prompt=str(track.get("text") or track.get("description") or "") or None,
                    generation_params=(track.get("metadata") or {}).get("generation_params") or {},
                    asset_payload=track,
                    asset_id=self._coerce_uuid((stored_asset or {}).get("id")),
                )
                await self._record_pipeline_prompt(
                    project_id,
                    phase=self._phase_to_name(phase),
                    prompt_type=f"audio_{group_name}",
                    prompt_text=str(track.get("text") or track.get("description") or "") or "",
                    entity_id=str(track.get("shot_id") or (stored_asset or {}).get("id") or ""),
                    entity_type="shot" if track.get("shot_id") else "asset",
                    metadata={
                        "asset_id": (stored_asset or {}).get("id"),
                        "group": group_name,
                        "character_id": track.get("character_id"),
                        "output_url": track.get("url"),
                        "generation_params": deepcopy(
                            (track.get("metadata") or {}).get("generation_params") or {}
                        ),
                    },
                )
                async with processed_lock:
                    processed += 1
                    current_processed = processed
                await self._update_runtime_progress(
                    project_id, phase, current_processed, total_items
                )

        tasks = [
            asyncio.create_task(persist_track(group_name, index, track))
            for group_name, tracks in audio_assets.items()
            for index, track in enumerate(tracks)
        ]
        if tasks:
            await asyncio.gather(*tasks)

    async def _persist_failed_shots(
        self,
        project_id: UUID,
        failed_shots: list[dict[str, Any]],
        phase: Phase,
    ) -> None:
        total_items = max(len(failed_shots), 1)
        processed = 0
        processed_lock = asyncio.Lock()

        async def persist_failed_shot(index: int, failed: dict[str, Any]) -> None:
            nonlocal processed
            async with self._persistence_semaphore:
                await self._upsert_shot(
                    project_id,
                    shot_id=str(failed.get("shot_id") or ""),
                    shot_type=(failed.get("metadata") or {}).get("shot_type"),
                    duration=float(failed.get("duration") or 0),
                    status="failed",
                    order_index=index,
                    action_description=failed.get("error"),
                )
                async with processed_lock:
                    processed += 1
                    current_processed = processed
                await self._update_runtime_progress(
                    project_id, phase, current_processed, total_items
                )

        tasks = [
            asyncio.create_task(persist_failed_shot(index, failed))
            for index, failed in enumerate(failed_shots)
        ]
        if tasks:
            await asyncio.gather(*tasks)

    async def _update_runtime_progress(
        self,
        project_id: UUID,
        phase: Phase,
        processed: int,
        total: int,
    ) -> None:
        if total <= 0:
            return
        async with self._progress_lock:
            try:
                status = await self._load_status(project_id)
            except Exception:
                logger.warning(
                    "Skipping runtime progress update due to status load failure",
                    extra={"project_id": str(project_id), "phase": self._phase_to_name(phase)},
                    exc_info=True,
                )
                return
            if status is None or status.status not in {"running", "checkpoint"}:
                return

            fraction = min(max(processed / total, 0.0), 1.0)
            phase_progress = min(0.95, 0.1 + (0.85 * fraction))
            if phase_progress <= status.phase_progress:
                return

            status.phase_progress = phase_progress
            status.overall_progress = weighted_overall_progress(phase, phase_progress)
            try:
                await self._save_status(project_id, status)
            except Exception:
                logger.warning(
                    "Skipping runtime progress persistence due to save failure",
                    extra={"project_id": str(project_id), "phase": self._phase_to_name(phase)},
                    exc_info=True,
                )
                return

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
        asset_repo: AssetRepo,
        project_id: UUID,
        entry: dict[str, Any],
        status: str,
    ) -> dict[str, Any] | None:
        return await self._persistence.upsert_asset(asset_repo, project_id, entry, status)

    async def _upsert_shot(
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
        await self._persistence.upsert_shot(
            project_id,
            shot_id=shot_id,
            shot_type=shot_type,
            duration=duration,
            status=status,
            order_index=order_index,
            action_description=action_description,
            shot_prompt=shot_prompt,
            frame_generation_prompt=frame_generation_prompt,
            animation_prompt=animation_prompt,
            start_frame_id=start_frame_id,
            video_clip_id=video_clip_id,
            file_url=file_url,
            thumbnail_url=thumbnail_url,
        )

    async def _persist_export(self, project_id: UUID, export_data: dict[str, Any]) -> None:
        await self._persistence.persist_export(project_id, export_data)

    async def _persist_project_documents(
        self,
        project_id: UUID,
        data: dict[str, Any],
    ) -> None:
        if not data:
            return
        try:
            await self._persistence.persist_project_documents(
                project_id,
                data,
                json_safe_fn=self._json_safe,
            )
        except Exception:
            await self._mark_degraded_reason(project_id, "document_persist_failed")

    async def _record_phase_audit(
        self,
        project_id: UUID,
        *,
        phase: Phase,
        action: str,
        phase_name: str,
        inputs: dict[str, Any] | None = None,
        outputs: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        context = await self.get_context(project_id)
        next_context, entry = append_audit_log_entry(
            context,
            phase=int(phase),
            action=action,
            phase_name=phase_name,
            inputs=inputs,
            outputs=outputs,
            error=error,
        )
        await self._apply_context_snapshot_update(
            project_id,
            next_context,
            reason="audit_log_update",
        )

        try:
            await self._persistence.persist_phase_audit(
                project_id,
                phase=int(phase),
                action=action,
                phase_name=phase_name,
                entry=entry,
                error=error,
            )
        except Exception:
            logger.warning(
                "Failed to persist phase audit entry -- pipeline will continue in degraded mode",
                extra={"project_id": str(project_id), "phase": phase_name, "action": action},
                exc_info=True,
            )
            await self._mark_degraded_reason(project_id, "audit_persist_failed")

    async def _record_prompt_version(
        self,
        project_id: UUID,
        *,
        prompt_id: str,
        prompt_snapshot: dict[str, Any],
        change_reason: str,
        user_feedback: str | None = None,
    ) -> None:
        if not prompt_id or not isinstance(prompt_snapshot, dict):
            return

        context = await self.get_context(project_id)
        next_context, entry, version_number = append_prompt_version(
            context,
            prompt_id=prompt_id,
            prompt_snapshot=prompt_snapshot,
            change_reason=change_reason,
            user_feedback=user_feedback,
        )
        await self._apply_context_snapshot_update(
            project_id,
            next_context,
            reason="prompt_version_update",
        )

        try:
            await self._persistence_gateway.create_prompt_version(
                {
                    "project_id": str(project_id),
                    "prompt_id": prompt_id,
                    "version_number": version_number,
                    "prompt_text": entry["prompt_text"],
                    "negative_prompt": entry.get("negative_prompt"),
                    "generation_params": entry["generation_params"],
                    "references_used": entry["references_used"],
                    "change_reason": change_reason,
                    "user_feedback": user_feedback,
                }
            )
        except Exception:
            logger.warning(
                "Failed to persist prompt version — pipeline will continue in degraded mode",
                extra={"project_id": str(project_id), "prompt_id": prompt_id},
                exc_info=True,
            )
            await self._mark_degraded_reason(project_id, "prompt_version_persist_failed")

    async def _record_generation_attempt(
        self,
        project_id: UUID,
        *,
        target_key: str,
        shot_id: str | None,
        status: str,
        prompt_text: str | None,
        full_prompt: str | None,
        generation_params: dict[str, Any],
        asset_payload: dict[str, Any],
        asset_id: UUID | None = None,
    ) -> None:
        if not target_key:
            return

        context = await self.get_context(project_id)
        next_context, entry, attempt_number = append_generation_attempt(
            context,
            target_key=target_key,
            status=status,
            prompt_text=prompt_text,
            full_prompt=full_prompt,
            generation_params=generation_params,
            asset_payload=asset_payload,
        )
        await self._apply_context_snapshot_update(
            project_id,
            next_context,
            reason="generation_attempt_update",
        )

        try:
            await self._persistence_gateway.create_generation_attempt(
                {
                    "project_id": str(project_id),
                    "asset_id": str(asset_id) if asset_id else None,
                    "shot_id": shot_id,
                    "attempt_number": attempt_number,
                    "status": status,
                    "prompt_text": prompt_text,
                    "negative_prompt": entry.get("negative_prompt"),
                    "full_prompt": full_prompt,
                    "generation_params": entry["generation_params"],
                    "provider": entry.get("provider"),
                    "model": entry.get("model"),
                    "seed": entry.get("seed"),
                    "inference_time_ms": entry.get("inference_time_ms"),
                    "error_message": entry.get("error_message"),
                    "qc_score": entry.get("qc_score"),
                    "qc_issues": entry.get("qc_issues", []),
                    "qc_suggestions": entry.get("qc_suggestions", []),
                }
            )
        except Exception:
            logger.warning(
                "Failed to persist generation attempt — pipeline will continue in degraded mode",
                extra={"project_id": str(project_id), "target_key": target_key},
                exc_info=True,
            )
            await self._mark_degraded_reason(project_id, "generation_attempt_persist_failed")

    async def _record_pipeline_prompt(
        self,
        project_id: UUID,
        *,
        phase: str,
        prompt_type: str,
        prompt_text: str,
        entity_id: str | None = None,
        entity_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        result = append_pipeline_prompt(
            await self.get_context(project_id),
            phase=phase,
            prompt_type=prompt_type,
            prompt_text=prompt_text,
            entity_id=entity_id,
            entity_type=entity_type,
            metadata=metadata,
        )
        if result is None:
            return

        next_context, entry = result
        await self._apply_context_snapshot_update(
            project_id,
            next_context,
            reason="pipeline_prompt_update",
        )

        try:
            await self._persistence_gateway.save_pipeline_prompt(
                project_id=project_id,
                phase=phase,
                prompt_type=prompt_type,
                prompt_text=entry["prompt_text"],
                entity_id=entity_id,
                entity_type=entity_type,
                metadata=entry["metadata"],
            )
        except Exception:
            logger.warning(
                "Failed to persist pipeline prompt — pipeline will continue in degraded mode",
                extra={
                    "project_id": str(project_id),
                    "phase": phase,
                    "prompt_type": prompt_type,
                },
                exc_info=True,
            )
            await self._mark_degraded_reason(project_id, "pipeline_prompt_persist_failed")

    @staticmethod
    def _coerce_uuid(value: Any) -> UUID | None:
        return coerce_uuid(value)

    async def _log_activity(
        self,
        project_id: UUID,
        event_type: str,
        category: str,
        message: str,
        details: dict[str, Any],
    ) -> None:
        try:
            await self._persistence.log_activity(
                project_id,
                event_type,
                category,
                message,
                details,
            )
        except Exception:
            await self._mark_degraded_reason(project_id, "activity_log_persist_failed")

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

    async def _save_status(
        self,
        project_id: UUID,
        status: PipelineStatus,
        *,
        prefer_admin: bool = True,
    ) -> None:
        await self._persistence.save_status(project_id, status, prefer_admin=prefer_admin)

    async def _load_status(
        self,
        project_id: UUID,
        *,
        prefer_admin: bool = True,
    ) -> PipelineStatus | None:
        return await self._persistence.load_status(
            project_id,
            prefer_admin=prefer_admin,
            load_bundle_snapshot_fn=self._load_bundle_snapshot,
        )

    def _map_phase_to_status(self, phase: Phase, pipeline_status: str) -> str:
        return self._persistence.map_phase_to_status(phase, pipeline_status)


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
    start_phase: Phase = Phase.IDEATION,
) -> None:
    orchestrator = get_pipeline_orchestrator()
    pipeline_context = dict(context or {})
    # Keep empty context empty so the orchestrator can load persisted bundle state.
    if initial_idea and pipeline_context.get("initial_idea") is None:
        pipeline_context["initial_idea"] = initial_idea
    await orchestrator.start_pipeline(project_id, pipeline_context, start_phase=start_phase)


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


async def extend_pipeline_scope(project_id: UUID, new_target_stage: str) -> None:
    orchestrator = get_pipeline_orchestrator()
    await orchestrator.extend_scope(project_id, new_target_stage)


async def continue_pipeline_stage(project_id: UUID) -> None:
    orchestrator = get_pipeline_orchestrator()
    await orchestrator.resume_to_next_stage(project_id)
