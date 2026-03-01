import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket
from pydantic import BaseModel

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

# New granular progress events
SHOT_GENERATION_STARTED = "shot_generation_started"
PHASE_ITEM_PROGRESS = "phase_item_progress"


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
        self._buffer_max_size = 50

    async def connect(
        self, websocket: WebSocket, project_id: str, user_id: str | None = None
    ) -> None:
        await websocket.accept()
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

        logger.info(f"WebSocket connected for project {project_id}")

    async def disconnect(self, websocket: WebSocket, project_id: str) -> None:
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

        logger.info(f"WebSocket disconnected from project {project_id}")

    async def send_personal_message(self, message: dict[str, Any], websocket: WebSocket) -> None:
        try:
            await websocket.send_json(message)
        except Exception as e:
            detail = str(e).lower()
            if (
                "websocket is not connected" in detail
                or 'need to call "accept" first' in detail
                or 'cannot call "send" once a close message has been sent' in detail
            ):
                logger.debug("Skipping send on disconnected websocket")
                return
            logger.warning(f"Failed to send personal message: {e}")

    def _buffer_event(self, project_id: str, message: dict[str, Any]) -> None:
        if project_id not in self._event_buffer:
            self._event_buffer[project_id] = []
        buf = self._event_buffer[project_id]
        buf.append(message)
        if len(buf) > self._buffer_max_size:
            self._event_buffer[project_id] = buf[-self._buffer_max_size :]

    def get_and_clear_buffer(self, project_id: str) -> list[dict[str, Any]]:
        return self._event_buffer.pop(project_id, [])

    async def broadcast_to_project(self, project_id: str, message: dict[str, Any]) -> None:
        self._buffer_event(project_id, message)

        if project_id not in self.active_connections:
            logger.info(
                "No active WebSocket connections for project %s, event %s buffered",
                project_id,
                message.get("type", "unknown"),
            )
            return

        disconnected = []
        connections = self.active_connections.get(project_id, [])

        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to broadcast to connection: {e}")
                disconnected.append(connection)

        for connection in disconnected:
            await self.disconnect(connection, project_id)

        logger.debug(
            "Broadcast %s to %d connections for project %s",
            message.get("type", "unknown"),
            len(connections) - len(disconnected),
            project_id,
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


async def emit_pipeline_event(
    project_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    event = create_event(event_type, project_id, payload)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))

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


async def emit_shot_generation_started(
    project_id: str,
    shot_id: str,
    shot_index: int,
    total_shots: int,
    phase: str,
    label: str,
) -> None:
    """Emit event when starting shot/frame/video generation."""
    payload = {
        "shot_id": shot_id,
        "shot_index": shot_index,
        "total_shots": total_shots,
        "phase": phase,
        "label": label,
        "progress": round((shot_index / total_shots) * 100, 1) if total_shots > 0 else 0,
    }
    event = create_event(SHOT_GENERATION_STARTED, project_id, payload)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))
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
) -> None:
    """Emit granular progress event for any phase item."""
    payload = {
        "phase": phase,
        "item_type": item_type,
        "item_id": item_id,
        "item_name": item_name,
        "current_item": current_item,
        "total_items": total_items,
        "status": status,
        "progress": round((current_item / total_items) * 100, 1) if total_items > 0 else 0,
    }
    event = create_event(PHASE_ITEM_PROGRESS, project_id, payload)
    await manager.broadcast_to_project(project_id, event.model_dump(mode="json"))
