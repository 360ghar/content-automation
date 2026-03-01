import asyncio
import json
import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.routes.access import ensure_project_access
from app.db import get_supabase
from app.utils.websocket import manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])

HEARTBEAT_INTERVAL = 30
HEARTBEAT_TIMEOUT = 60


def _is_expected_disconnect(error: Exception) -> bool:
    if isinstance(error, WebSocketDisconnect):
        return True
    message = str(error).lower()
    return (
        "websocket is not connected" in message
        or 'need to call "accept" first' in message
        or 'cannot call "receive" once a disconnect message has been received' in message
    )


@router.websocket("/ws/{project_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    project_id: str,
    user_id: str | None = None,
) -> None:
    logger.info("WebSocket connection requested", extra={"project_id": project_id})
    authenticated_user_id = await authenticate_websocket(websocket, project_id, user_id)
    if not authenticated_user_id:
        logger.warning("WebSocket authentication failed", extra={"project_id": project_id})
        return

    logger.info(
        "WebSocket authenticated",
        extra={"project_id": project_id, "user_id": authenticated_user_id},
    )
    await manager.connect(websocket, project_id, authenticated_user_id)

    try:
        await send_connection_ack(websocket, project_id)

        heartbeat_task = asyncio.create_task(heartbeat_handler(websocket, project_id))

        try:
            await message_handler(websocket, project_id)
        finally:
            heartbeat_task.cancel()
            try:
                await heartbeat_task
            except asyncio.CancelledError:
                pass

    except WebSocketDisconnect:
        logger.info(f"Client disconnected from project {project_id}")
    except RuntimeError as e:
        if _is_expected_disconnect(e):
            logger.info(f"Client disconnected from project {project_id}")
        else:
            logger.error(f"WebSocket runtime error for project {project_id}: {e}")
    except Exception as e:
        if _is_expected_disconnect(e):
            logger.info(f"Client disconnected from project {project_id}")
        else:
            logger.error(f"WebSocket error for project {project_id}: {e}")
    finally:
        await manager.disconnect(websocket, project_id)


@router.websocket("/ws")
async def websocket_endpoint_query(websocket: WebSocket) -> None:
    project_id = websocket.query_params.get("project")
    user_id = websocket.query_params.get("user_id")
    if not project_id:
        logger.warning("WebSocket query endpoint missing project parameter")
        await websocket.close(code=1008, reason="Missing project query parameter")
        return
    logger.debug(
        "WebSocket query endpoint routing to project websocket", extra={"project_id": project_id}
    )
    await websocket_endpoint(websocket, project_id, user_id)


def _extract_bearer_token(websocket: WebSocket) -> str | None:
    token = websocket.query_params.get("token")
    if token:
        return token
    auth_header = websocket.headers.get("authorization")
    if not auth_header:
        return None
    if auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1]
    return None


async def authenticate_websocket(
    websocket: WebSocket, project_id: str, user_id: str | None
) -> str | None:
    logger.debug("Authenticating websocket", extra={"project_id": project_id})
    token = _extract_bearer_token(websocket)
    _ = user_id

    if not token:
        logger.warning("WebSocket auth failed: missing token", extra={"project_id": project_id})
        await websocket.close(code=1008, reason="Authentication required")
        return None

    try:
        payload = await get_supabase().get_user(token)
    except Exception:
        logger.warning("WebSocket auth failed: invalid token", extra={"project_id": project_id})
        await websocket.close(code=1008, reason="Invalid token")
        return None

    resolved_user_id = payload.get("id")
    if not resolved_user_id:
        logger.warning("WebSocket auth failed: missing user id", extra={"project_id": project_id})
        await websocket.close(code=1008, reason="Invalid token payload")
        return None

    try:
        await ensure_project_access(UUID(project_id), UUID(str(resolved_user_id)))
    except Exception:
        logger.warning(
            "WebSocket auth failed: project access denied",
            extra={"project_id": project_id, "user_id": str(resolved_user_id)},
        )
        await websocket.close(code=1008, reason="Access denied")
        return None

    logger.debug(
        "WebSocket auth succeeded",
        extra={"project_id": project_id, "user_id": str(resolved_user_id)},
    )
    return str(resolved_user_id)


async def send_connection_ack(websocket: WebSocket, project_id: str) -> None:
    logger.debug("Sending WebSocket connection ack", extra={"project_id": project_id})
    await manager.send_personal_message(
        {
            "type": "connection_ack",
            "project_id": project_id,
            "message": "Connected to project updates",
        },
        websocket,
    )
    # Replay any buffered events that occurred before this client connected
    buffered = manager.get_and_clear_buffer(project_id)
    for event in buffered:
        await manager.send_personal_message(event, websocket)
    if buffered:
        logger.info(
            "Replayed %d buffered events to new WebSocket for project %s",
            len(buffered),
            project_id,
        )


async def message_handler(websocket: WebSocket, project_id: str) -> None:
    logger.debug("WebSocket message handler started", extra={"project_id": project_id})
    while True:
        try:
            data = await asyncio.wait_for(
                websocket.receive_text(),
                timeout=HEARTBEAT_TIMEOUT,
            )

            try:
                message = json.loads(data)
                logger.debug(
                    "WebSocket message received",
                    extra={"project_id": project_id, "message_type": message.get("type")},
                )
                await handle_message(websocket, project_id, message)
            except json.JSONDecodeError:
                logger.warning("WebSocket invalid JSON payload", extra={"project_id": project_id})
                await manager.send_personal_message(
                    {"type": "error", "message": "Invalid JSON format"},
                    websocket,
                )

        except asyncio.TimeoutError:
            logger.warning(f"Connection timeout for project {project_id}")
            await manager.send_personal_message(
                {"type": "timeout", "message": "Connection timed out"},
                websocket,
            )
            break


async def handle_message(
    websocket: WebSocket,
    project_id: str,
    message: dict[str, Any],
) -> None:
    message_type = message.get("type")
    logger.debug(
        "Handling websocket message", extra={"project_id": project_id, "message_type": message_type}
    )

    if message_type == "ping":
        await handle_ping(websocket)
    elif message_type == "pong":
        pass
    elif message_type == "subscribe":
        await handle_subscribe(websocket, project_id, message)
    elif message_type == "unsubscribe":
        await handle_unsubscribe(websocket, project_id, message)
    else:
        await manager.send_personal_message(
            {"type": "error", "message": f"Unknown message type: {message_type}"},
            websocket,
        )


async def handle_ping(websocket: WebSocket) -> None:
    logger.debug("Handling websocket ping")
    await manager.send_personal_message({"type": "pong"}, websocket)


async def handle_subscribe(
    websocket: WebSocket,
    project_id: str,
    message: dict[str, Any],
) -> None:
    events = message.get("events", [])
    logger.info("WebSocket subscribed", extra={"project_id": project_id, "events": events})
    await manager.send_personal_message(
        {
            "type": "subscribed",
            "project_id": project_id,
            "events": events,
            "message": f"Subscribed to events: {events}",
        },
        websocket,
    )


async def handle_unsubscribe(
    websocket: WebSocket,
    project_id: str,
    message: dict[str, Any],
) -> None:
    events = message.get("events", [])
    logger.info("WebSocket unsubscribed", extra={"project_id": project_id, "events": events})
    await manager.send_personal_message(
        {
            "type": "unsubscribed",
            "project_id": project_id,
            "events": events,
            "message": f"Unsubscribed from events: {events}",
        },
        websocket,
    )


async def heartbeat_handler(websocket: WebSocket, project_id: str) -> None:
    logger.debug("Heartbeat handler started", extra={"project_id": project_id})
    while True:
        try:
            await asyncio.sleep(HEARTBEAT_INTERVAL)
            await manager.send_personal_message(
                {"type": "ping", "project_id": project_id},
                websocket,
            )
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.debug(f"Heartbeat error: {e}")
            break
