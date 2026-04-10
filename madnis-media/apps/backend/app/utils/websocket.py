import asyncio
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import WebSocket
from pydantic import BaseModel

from app.pipeline.bundle_store import ProductionBundleStore
from app.utils.logger import shorten_id
from app.utils.trace_context import get_run_id

logger = logging.getLogger(__name__)


PIPELINE_STARTED = "pipeline_started"
PIPELINE_PHASE_CHANGED = "pipeline_phase_changed"
PHASE_CHANGED = "phase_changed"
PIPELINE_PROGRESS = "pipeline_progress"
PIPELINE_COMPLETE = "pipeline_complete"
PIPELINE_ERROR = "pipeline_error"
ASSET_GENERATED = "asset_generated"
ASSET_QC_RESULT = "asset_qc_result"
SHOT_FRAME_COMPLETE = "shot_frame_complete"
SHOT_VIDEO_COMPLETE = "shot_video_complete"
SHOT_FAILED = "shot_failed"
CHECKPOINT_REACHED = "checkpoint_reached"
COST_UPDATED = "cost_updated"
TIME_ESTIMATE = "time_estimate"
PROCESSING_LOG = "processing_log"
ARTIFACT_UPSERT = "artifact_upsert"
ARTIFACT_DELTA = "artifact_delta"
ARTIFACT_COMPLETE = "artifact_complete"

# New granular progress events
SHOT_GENERATION_STARTED = "shot_generation_started"
PHASE_ITEM_PROGRESS = "phase_item_progress"

# Stage-gate execution events
STAGE_COMPLETE = "stage_complete"
SCOPE_REACHED = "scope_reached"

# Pipeline chat integration events
PIPELINE_CHAT_MESSAGE = "pipeline_chat_message"

# Media generation lifecycle events
MEDIA_GENERATION_STARTED = "media_generation_started"
MEDIA_GENERATION_COMPLETE = "media_generation_complete"

MAX_BUFFERED_PROJECTS = 100

_bundle_store = ProductionBundleStore()


class WebSocketEvent(BaseModel):
    type: str
    project_id: str
    timestamp: datetime
    payload: dict[str, Any]


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: dict[str, list[WebSocket]] = {}
        self._user_connections: dict[str, list[WebSocket]] = {}
        self._connection_metadata: dict[int, dict[str, Any]] = {}
        self._lock = asyncio.Lock()
        self._event_buffer: dict[str, list[dict[str, Any]]] = {}
        self._event_buffer_updated_at: dict[str, float] = {}
        self._buffer_max_size = 50
        self._buffer_retention_seconds = 24 * 60 * 60.0
        self._buffer_prune_interval_seconds = 5 * 60.0
        self._buffer_miss_log_window_seconds = 5.0
        self._buffer_miss_log_cache: dict[tuple[str, str], float] = {}
        self._event_counters: dict[str, int] = {}
        self._buffer_prune_task: asyncio.Task | None = None

    def _ensure_buffer_prune_task(self) -> None:
        if self._buffer_prune_task and not self._buffer_prune_task.done():
            return

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return

        self._buffer_prune_task = loop.create_task(self._buffer_prune_loop())

    async def _buffer_prune_loop(self) -> None:
        while True:
            await asyncio.sleep(self._buffer_prune_interval_seconds)
            self._prune_stale_buffers()

    async def shutdown(self) -> None:
        """Cancel background tasks and clear all state."""
        if self._buffer_prune_task and not self._buffer_prune_task.done():
            self._buffer_prune_task.cancel()
            try:
                await self._buffer_prune_task
            except asyncio.CancelledError:
                pass
        self._buffer_prune_task = None
        self.active_connections.clear()
        self._user_connections.clear()
        self._connection_metadata.clear()
        self._event_buffer.clear()
        self._event_buffer_updated_at.clear()
        self._buffer_miss_log_cache.clear()
        self._event_counters.clear()

    async def connect(
        self,
        websocket: WebSocket,
        project_id: str,
        user_id: str | None = None,
        skip_accept: bool = False,
    ) -> None:
        if not skip_accept:
            await websocket.accept()
        self._ensure_buffer_prune_task()
        self._prune_stale_buffers()
        async with self._lock:
            if project_id not in self.active_connections:
                self.active_connections[project_id] = []
            self.active_connections[project_id].append(websocket)

            if user_id:
                if user_id not in self._user_connections:
                    self._user_connections[user_id] = []
                self._user_connections[user_id].append(websocket)

            self._connection_metadata[id(websocket)] = {
                "project_id": project_id,
                "user_id": user_id,
                "connected_at": datetime.now(timezone.utc),
            }

        logger.info(
            "ws.connected",
            extra={
                "project_id": shorten_id(project_id),
                "connections": self.get_project_connections(project_id),
            },
        )

    async def disconnect(self, websocket: WebSocket, project_id: str) -> None:
        self._prune_stale_buffers()
        async with self._lock:
            if project_id in self.active_connections:
                if websocket in self.active_connections[project_id]:
                    self.active_connections[project_id].remove(websocket)
                if not self.active_connections[project_id]:
                    del self.active_connections[project_id]

            metadata = self._connection_metadata.pop(id(websocket), {})
            user_id = metadata.get("user_id")
            if user_id and user_id in self._user_connections:
                if websocket in self._user_connections[user_id]:
                    self._user_connections[user_id].remove(websocket)
                if not self._user_connections[user_id]:
                    del self._user_connections[user_id]

        logger.info("ws.disconnected", extra={"project_id": shorten_id(project_id)})

    async def send_personal_message(self, message: dict[str, Any], websocket: WebSocket) -> None:
        try:
            await websocket.send_json(message)
        except Exception as e:
            detail = str(e).lower()
            if (
                "websocket is not connected" in detail
                or 'need to call "accept" first' in detail
                or 'cannot call "send" once a close message has been sent' in detail
                or "connection reset" in detail
                or "broken pipe" in detail
                or "connection closed" in detail
            ):
                logger.debug("Skipping send on disconnected websocket")
                return
            if isinstance(e, (ConnectionError, RuntimeError, OSError)):
                logger.debug("Skipping send on disconnected websocket: %s", e)
                return
            logger.warning("Failed to send personal message: %s", e)

    def _buffer_event(self, project_id: str, message: dict[str, Any]) -> None:
        self._ensure_buffer_prune_task()
        self._prune_stale_buffers()
        if project_id not in self._event_buffer:
            # Evict the oldest buffered project if we're at the cap
            if len(self._event_buffer) >= MAX_BUFFERED_PROJECTS:
                self._evict_oldest_buffered_project()
            self._event_buffer[project_id] = []
        try:
            event_id = int(message.get("event_id"))
        except (TypeError, ValueError):
            event_id = self._event_counters.get(project_id, 0) + 1
            message["event_id"] = event_id
        self._event_counters[project_id] = max(self._event_counters.get(project_id, 0), event_id)
        buf = self._event_buffer[project_id]
        buf.append(message)
        if len(buf) > self._buffer_max_size:
            self._event_buffer[project_id] = buf[-self._buffer_max_size :]
        self._event_buffer_updated_at[project_id] = datetime.now(timezone.utc).timestamp()

    def get_and_clear_buffer(self, project_id: str) -> list[dict[str, Any]]:
        self._prune_stale_buffers()
        self._event_buffer_updated_at.pop(project_id, None)
        return self._event_buffer.pop(project_id, [])

    def get_buffer(self, project_id: str, last_event_id: int | None = None) -> list[dict[str, Any]]:
        self._prune_stale_buffers()
        events = list(self._event_buffer.get(project_id, []))
        if last_event_id is None:
            return events
        return [event for event in events if int(event.get("event_id") or 0) > last_event_id]

    def clear_buffer(self, project_id: str) -> None:
        """Clear the event buffer for a project without returning the events.

        Call this when a project completes or is deleted to prevent memory leaks.
        """
        self._event_buffer.pop(project_id, None)
        self._event_buffer_updated_at.pop(project_id, None)
        self._event_counters.pop(project_id, None)
        # Also clear any buffer miss log cache entries for this project
        keys_to_remove = [k for k in self._buffer_miss_log_cache if k[0] == project_id]
        for key in keys_to_remove:
            del self._buffer_miss_log_cache[key]

    def _prune_stale_buffers(self, now_timestamp: float | None = None) -> None:
        now = now_timestamp if now_timestamp is not None else datetime.now(timezone.utc).timestamp()
        stale_projects = [
            project_id
            for project_id, updated_at in self._event_buffer_updated_at.items()
            if not self.active_connections.get(project_id)
            and (now - updated_at) >= self._buffer_retention_seconds
        ]
        for project_id in stale_projects:
            self.clear_buffer(project_id)

        # Clean up _buffer_miss_log_cache entries for projects that have no
        # active connections and no event buffer to prevent unbounded growth.
        orphaned_keys = [
            k
            for k in self._buffer_miss_log_cache
            if not self.active_connections.get(k[0]) and k[0] not in self._event_buffer
        ]
        for key in orphaned_keys:
            del self._buffer_miss_log_cache[key]

    def _evict_oldest_buffered_project(self) -> None:
        """Evict the buffered project with the oldest update timestamp.

        Called when the number of buffered projects reaches MAX_BUFFERED_PROJECTS
        to prevent unbounded memory growth.
        """
        if not self._event_buffer_updated_at:
            return
        # Only consider projects without active connections for eviction
        candidates = {
            pid: ts
            for pid, ts in self._event_buffer_updated_at.items()
            if not self.active_connections.get(pid)
        }
        if not candidates:
            # All buffered projects have active connections; evict the globally oldest
            candidates = dict(self._event_buffer_updated_at)
        oldest_project = min(candidates, key=candidates.get)  # type: ignore[arg-type]
        logger.debug(
            "ws.buffer_eviction",
            extra={
                "project_id": shorten_id(oldest_project),
                "buffered_projects": len(self._event_buffer),
            },
        )
        self.clear_buffer(oldest_project)

    def _should_log_buffer_miss(self, project_id: str, event_type: str) -> bool:
        cache_key = (project_id, event_type)
        now = datetime.now(timezone.utc).timestamp()
        last_logged_at = self._buffer_miss_log_cache.get(cache_key)
        self._buffer_miss_log_cache[cache_key] = now
        if last_logged_at is None:
            return True
        return (now - last_logged_at) >= self._buffer_miss_log_window_seconds

    async def broadcast_to_project(self, project_id: str, message: dict[str, Any]) -> None:
        self._buffer_event(project_id, message)

        if project_id not in self.active_connections:
            event_type = str(message.get("type", "unknown"))
            if self._should_log_buffer_miss(project_id, event_type) and event_type not in {
                ARTIFACT_UPSERT,
                ARTIFACT_DELTA,
                PHASE_ITEM_PROGRESS,
            }:
                logger.debug(
                    "ws.buffered_without_connections",
                    extra={"project_id": shorten_id(project_id), "event": event_type},
                )
            return

        disconnected = []
        connections = self.active_connections.get(project_id, [])

        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.warning("ws.broadcast_failed", extra={"error": str(e)})
                disconnected.append(connection)

        for connection in disconnected:
            await self.disconnect(connection, project_id)

        event_type = str(message.get("type", "unknown"))
        delivered = len(connections) - len(disconnected)
        if (
            event_type
            not in {
                ARTIFACT_UPSERT,
                ARTIFACT_DELTA,
                PHASE_ITEM_PROGRESS,
            }
            or delivered > 1
        ):
            logger.debug(
                "ws.broadcast",
                extra={
                    "project_id": shorten_id(project_id),
                    "event": event_type,
                    "connections": delivered,
                },
            )

    async def broadcast_to_user(self, user_id: str, message: dict[str, Any]) -> None:
        if user_id not in self._user_connections:
            return

        disconnected = []
        connections = self._user_connections.get(user_id, [])

        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to broadcast to user connection: {e}")
                disconnected.append(connection)

        for connection in disconnected:
            metadata = self._connection_metadata.get(id(connection), {})
            project_id = metadata.get("project_id")
            if project_id:
                await self.disconnect(connection, project_id)

    def get_project_connections(self, project_id: str) -> int:
        return len(self.active_connections.get(project_id, []))

    def get_user_connections(self, user_id: str) -> int:
        return len(self._user_connections.get(user_id, []))

    def get_total_connections(self) -> int:
        return sum(len(conns) for conns in self.active_connections.values())


manager = ConnectionManager()


def create_event(event_type: str, project_id: str, payload: dict[str, Any]) -> WebSocketEvent:
    return WebSocketEvent(
        type=event_type,
        project_id=project_id,
        timestamp=datetime.now(timezone.utc),
        payload=payload,
    )


def _default_bundle_status() -> dict[str, Any]:
    return {
        "current_phase": 0,
        "phase_progress": 0.0,
        "overall_progress": 0.0,
        "status": "pending",
        "error": None,
        "checkpoint_data": {},
        "retry_count": 0,
        "retry_history": [],
        "phase_timestamps": {},
        "last_cost_estimate": 0.0,
        "last_time_estimate_seconds": 0,
        "started_at": None,
        "completed_at": None,
    }


async def _save_bundle_snapshot(
    project_uuid: UUID,
    *,
    status: dict[str, Any],
    context: dict[str, Any],
    reason: str,
) -> None:
    await _bundle_store.save_async(
        project_uuid,
        status=status,
        context=context,
        reason=reason,
    )


async def _persist_live_generation(project_id: str, payload: dict[str, Any]) -> None:
    try:
        project_uuid = UUID(project_id)
    except Exception:
        return

    snapshot = _bundle_store.load(project_uuid)
    if not isinstance(snapshot, dict) or not snapshot:
        return
    status = snapshot.get("status") if isinstance(snapshot.get("status"), dict) else {}
    context = snapshot.get("context") if isinstance(snapshot.get("context"), dict) else {}
    current_items = context.get("live_generations")
    live_generations = list(current_items) if isinstance(current_items, list) else []

    item_key = str(
        payload.get("key")
        or f"{payload.get('phase')}:{payload.get('item_type')}:{payload.get('item_id')}"
    )
    merged_payload = {
        **next((item for item in live_generations if str(item.get("key")) == item_key), {}),
        **payload,
        "key": item_key,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if not merged_payload.get("started_at"):
        merged_payload["started_at"] = merged_payload["updated_at"]

    remaining_items = [item for item in live_generations if str(item.get("key")) != item_key]
    remaining_items.append(merged_payload)
    remaining_items.sort(key=lambda item: str(item.get("updated_at") or ""), reverse=True)

    context["live_generations"] = remaining_items[:200]
    await _save_bundle_snapshot(
        project_uuid,
        status=status or _default_bundle_status(),
        context=context,
        reason="live_generation_update",
    )


async def _persist_artifact(project_id: str, artifact: dict[str, Any]) -> dict[str, Any] | None:
    return await _persist_artifact_with_options(project_id, artifact, bump_sequence=True)


async def _persist_artifact_with_options(
    project_id: str,
    artifact: dict[str, Any],
    *,
    bump_sequence: bool,
) -> dict[str, Any] | None:
    try:
        project_uuid = UUID(project_id)
    except Exception:
        return None

    snapshot = _bundle_store.load(project_uuid)
    if not isinstance(snapshot, dict) or not snapshot:
        return None
    status = snapshot.get("status") if isinstance(snapshot.get("status"), dict) else {}
    context = snapshot.get("context") if isinstance(snapshot.get("context"), dict) else {}
    current_items = context.get("artifacts")
    artifacts = list(current_items) if isinstance(current_items, list) else []

    artifact_id = str(artifact.get("id") or "").strip()
    if not artifact_id:
        return None

    existing = next(
        (
            item
            for item in artifacts
            if isinstance(item, dict) and str(item.get("id") or "") == artifact_id
        ),
        {},
    )
    merged = {
        **existing,
        **artifact,
        "id": artifact_id,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if not merged.get("created_at"):
        merged["created_at"] = merged["updated_at"]
    if not merged.get("run_id") and status.get("run_id"):
        merged["run_id"] = status.get("run_id")
    if bump_sequence:
        raw_current_sequence = context.get("event_sequence", 0)
        try:
            current_sequence = int(raw_current_sequence)
        except (TypeError, ValueError):
            current_sequence = 0

        if artifact.get("sequence") is not None:
            merged["sequence"] = int(artifact["sequence"])
            context["event_sequence"] = max(current_sequence, merged["sequence"])
        else:
            merged["sequence"] = current_sequence + 1
            context["event_sequence"] = merged["sequence"]

    full_text = merged.get("full_text")
    if isinstance(full_text, str):
        merged["preview_text"] = full_text[-280:] if full_text else merged.get("preview_text", "")

    remaining_items = [
        item
        for item in artifacts
        if not (isinstance(item, dict) and str(item.get("id") or "") == artifact_id)
    ]
    remaining_items.append(merged)
    remaining_items.sort(
        key=lambda item: str(item.get("updated_at") or item.get("created_at") or ""),
        reverse=True,
    )

    context["artifacts"] = remaining_items[:400]
    await _save_bundle_snapshot(
        project_uuid,
        status=status or _default_bundle_status(),
        context=context,
        reason="artifact_update",
    )
    return merged


def _artifact_id_from_payload(payload: dict[str, Any]) -> str:
    key = str(
        payload.get("key")
        or f"{payload.get('phase')}:{payload.get('item_type')}:{payload.get('item_id')}"
    )
    return f"artifact:{key}"


def _infer_artifact_kind(payload: dict[str, Any]) -> str:
    item_type = str(payload.get("item_type") or "").lower()
    output_url = payload.get("output_url")
    thumbnail_url = payload.get("thumbnail_url")
    if item_type in {"frame", "start_frame", "style_frame", "character_ref", "location_ref"}:
        return "image"
    if item_type in {"video", "video_clip"}:
        return "video"
    if item_type in {"audio", "dialogue", "music", "sfx"}:
        return "audio"
    if item_type in {"shot_prompt", "script_structure", "shot_expansion"}:
        return "prompt"
    if output_url or thumbnail_url:
        return "media"
    return "text"


def _artifact_payload_from_live_generation(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": _artifact_id_from_payload(payload),
        "phase": str(payload.get("phase") or ""),
        "source_type": "phase_item",
        "source_id": str(
            payload.get("item_id") or payload.get("shot_id") or payload.get("key") or ""
        ),
        "artifact_kind": _infer_artifact_kind(payload),
        "title": str(payload.get("item_name") or payload.get("label") or "Artifact"),
        "status": str(payload.get("status") or "generating"),
        "preview_text": str(payload.get("stream_text") or payload.get("prompt_text") or ""),
        "url": payload.get("output_url"),
        "thumbnail_url": payload.get("thumbnail_url"),
        "metadata": {
            **(payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}),
            "prompt_text": payload.get("prompt_text"),
            "stream_text": payload.get("stream_text"),
            "item_type": payload.get("item_type"),
            "item_name": payload.get("item_name"),
        },
    }


_CRITICAL_EVENT_TYPES = frozenset({PIPELINE_ERROR, PIPELINE_COMPLETE, CHECKPOINT_REACHED})


async def emit_pipeline_event(
    project_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    run_id = get_run_id()
    if run_id:
        payload["run_id"] = run_id

    event = create_event(event_type, project_id, payload)
    message = event.model_dump(mode="json")

    try:
        await manager.broadcast_to_project(project_id, message)
    except Exception:
        # For critical events, retry once with a short delay before buffering
        if event_type in _CRITICAL_EVENT_TYPES:
            try:
                await asyncio.sleep(0.5)
                await manager.broadcast_to_project(project_id, message)
            except Exception:
                logger.warning(
                    "ws.emit_retry_failed — buffering critical event",
                    extra={"project_id": project_id, "event_type": event_type},
                    exc_info=True,
                )
        else:
            logger.warning(
                "ws.emit_failed — buffering event",
                extra={"project_id": project_id, "event_type": event_type},
                exc_info=True,
            )

    # Only log significant pipeline events (not every progress update)
    significant_events = {
        PHASE_CHANGED,
        PIPELINE_COMPLETE,
        PIPELINE_ERROR,
        CHECKPOINT_REACHED,
    }
    if event_type in significant_events:
        logger.info(
            "Pipeline event %s for project %s",
            event_type,
            project_id,
        )


async def emit_asset_event(
    project_id: str,
    asset_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    payload["asset_id"] = asset_id
    event = create_event(event_type, project_id, payload)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_shot_event(
    project_id: str,
    shot_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    payload["shot_id"] = shot_id
    event = create_event(event_type, project_id, payload)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_processing_log(
    project_id: str,
    level: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> None:
    log_func = getattr(logger, level, logger.info)
    log_func("Processing [%s]: %s %s", project_id, message, details or {})

    payload = {
        "level": level,
        "message": message,
        "details": details or {},
    }
    event = create_event(PROCESSING_LOG, project_id, payload)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_artifact_upsert(project_id: str, artifact: dict[str, Any]) -> None:
    persisted = await _persist_artifact(project_id, artifact)
    if not persisted:
        return
    event = create_event(ARTIFACT_UPSERT, project_id, persisted)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_artifact_delta(project_id: str, artifact_id: str, delta: str) -> None:
    if not delta:
        return

    persisted = await _persist_artifact_with_options(
        project_id,
        {"id": artifact_id},
        bump_sequence=False,
    )
    if not persisted:
        return

    current_full_text = str(persisted.get("full_text") or "")
    next_full_text = f"{current_full_text}{delta}"
    persisted = await _persist_artifact(
        project_id,
        {
            "id": artifact_id,
            "full_text": next_full_text,
        },
    )
    if not persisted:
        return

    event = create_event(
        ARTIFACT_DELTA,
        project_id,
        {
            "artifact_id": artifact_id,
            "delta": delta,
            "sequence": persisted.get("sequence"),
            "updated_at": persisted.get("updated_at"),
            "preview_text": persisted.get("preview_text"),
        },
    )
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_artifact_complete(
    project_id: str,
    artifact_id: str,
    artifact: dict[str, Any] | None = None,
) -> None:
    persisted = await _persist_artifact(
        project_id,
        {
            "id": artifact_id,
            "status": "complete",
            **(artifact or {}),
        },
    )
    if not persisted:
        return
    event = create_event(ARTIFACT_COMPLETE, project_id, persisted)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_shot_generation_started(
    project_id: str,
    shot_id: str,
    shot_index: int,
    total_shots: int,
    phase: str,
    label: str,
    prompt_text: str | None = None,
    stream_text: str | None = None,
    thumbnail_url: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Emit event when starting shot/frame/video generation."""
    payload = {
        "key": f"{phase}:shot:{shot_id or shot_index}",
        "shot_id": shot_id,
        "shot_index": shot_index,
        "total_shots": total_shots,
        "phase": phase,
        "label": label,
        "item_type": "shot",
        "item_id": shot_id,
        "item_name": label,
        "status": "generating",
        "progress": round((shot_index / total_shots) * 100, 1) if total_shots > 0 else 0,
    }
    if prompt_text:
        payload["prompt_text"] = prompt_text
    if stream_text:
        payload["stream_text"] = stream_text
    if thumbnail_url:
        payload["thumbnail_url"] = thumbnail_url
    if metadata:
        payload["metadata"] = metadata
    await _persist_live_generation(project_id, payload)
    event = create_event(SHOT_GENERATION_STARTED, project_id, payload)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))
    await emit_artifact_upsert(project_id, _artifact_payload_from_live_generation(payload))
    logger.info(
        "Shot generation started: %s (%d/%d) for project %s",
        label,
        shot_index + 1,
        total_shots,
        project_id,
    )


async def emit_phase_item_progress(
    project_id: str,
    phase: str,
    item_type: str,
    item_id: str,
    item_name: str,
    current_item: int,
    total_items: int,
    status: str = "generating",
    prompt_text: str | None = None,
    stream_text: str | None = None,
    output_url: str | None = None,
    thumbnail_url: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Emit granular progress event for any phase item."""
    payload = {
        "key": f"{phase}:{item_type}:{item_id or current_item}",
        "phase": phase,
        "item_type": item_type,
        "item_id": item_id,
        "item_name": item_name,
        "current_item": current_item,
        "total_items": total_items,
        "status": status,
        "progress": round((current_item / total_items) * 100, 1) if total_items > 0 else 0,
    }
    if prompt_text:
        payload["prompt_text"] = prompt_text
    if stream_text:
        payload["stream_text"] = stream_text
    if output_url:
        payload["output_url"] = output_url
    if thumbnail_url:
        payload["thumbnail_url"] = thumbnail_url
    if metadata:
        payload["metadata"] = metadata
    await _persist_live_generation(project_id, payload)
    event = create_event(PHASE_ITEM_PROGRESS, project_id, payload)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))
    await emit_artifact_upsert(project_id, _artifact_payload_from_live_generation(payload))


async def emit_stage_complete(
    project_id: str,
    *,
    completed_stage: str,
    next_stage: str | None,
    can_continue: bool,
    summary: str = "",
) -> None:
    """Emit when a pipeline stage completes and auto-pauses for review."""
    payload = {
        "completed_stage": completed_stage,
        "next_stage": next_stage,
        "can_continue": can_continue,
        "summary": summary,
    }
    event = WebSocketEvent(
        type=STAGE_COMPLETE,
        project_id=project_id,
        timestamp=datetime.now(timezone.utc),
        payload=payload,
    )
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_scope_reached(
    project_id: str,
    *,
    completed_stage: str,
    next_stage: str | None,
    message: str = "",
) -> None:
    """Emit when pipeline reaches the user's target scope and stops."""
    payload = {
        "completed_stage": completed_stage,
        "next_stage": next_stage,
        "message": message,
    }
    event = WebSocketEvent(
        type=SCOPE_REACHED,
        project_id=project_id,
        timestamp=datetime.now(timezone.utc),
        payload=payload,
    )
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_pipeline_chat_message(
    project_id: str,
    *,
    message_type: str,  # "text_stream" | "image_skeleton" | "image_complete" | "status"
    content: str = "",
    phase: str = "",
    metadata: dict[str, Any] | None = None,
) -> None:
    """Emit a pipeline event that should be displayed in the chat UI."""
    payload = {
        "message_type": message_type,
        "content": content,
        "phase": phase,
        "metadata": metadata or {},
    }
    event = WebSocketEvent(
        type=PIPELINE_CHAT_MESSAGE,
        project_id=project_id,
        timestamp=datetime.now(timezone.utc),
        payload=payload,
    )
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_media_generation_started(
    project_id: str,
    *,
    item_id: str,
    item_type: str,  # "image" | "video" | "audio"
    item_name: str,
    phase: str,
) -> None:
    """Emit when media generation starts (triggers skeleton loader in UI)."""
    payload = {
        "item_id": item_id,
        "item_type": item_type,
        "item_name": item_name,
        "phase": phase,
    }
    event = WebSocketEvent(
        type=MEDIA_GENERATION_STARTED,
        project_id=project_id,
        timestamp=datetime.now(timezone.utc),
        payload=payload,
    )
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))


async def emit_media_generation_complete(
    project_id: str,
    *,
    item_id: str,
    item_type: str,
    item_name: str,
    output_url: str,
    phase: str,
) -> None:
    """Emit when media generation completes (replaces skeleton with content in UI)."""
    payload = {
        "item_id": item_id,
        "item_type": item_type,
        "item_name": item_name,
        "output_url": output_url,
        "phase": phase,
    }
    event = WebSocketEvent(
        type=MEDIA_GENERATION_COMPLETE,
        project_id=project_id,
        timestamp=datetime.now(timezone.utc),
        payload=payload,
    )
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))
