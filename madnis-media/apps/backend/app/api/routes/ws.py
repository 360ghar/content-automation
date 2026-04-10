import asyncio
import json
import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.routes.access import ensure_project_access
from app.db import get_supabase
from app.utils.request_context import update_request_context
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


def _parse_last_event_id(raw_value: str | None) -> int | None:
    if raw_value is None or raw_value == "":
        return None
    try:
        parsed = int(raw_value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


@router.websocket("/ws/{project_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    project_id: str,
    user_id: str | None = None,
) -> None:
    last_event_id = _parse_last_event_id(websocket.query_params.get("last_event_id"))
    try:
        UUID(project_id)
    except ValueError:
        logger.warning("WebSocket invalid project_id format", extra={"project_id": project_id})
        await websocket.close(code=1008, reason="Invalid project ID format")
        return

    authenticated_user_id, already_accepted = await authenticate_websocket(
        websocket, project_id, user_id
    )
    if not authenticated_user_id:
        return

    await manager.connect(
        websocket, project_id, authenticated_user_id, skip_accept=already_accepted
    )

    try:
        await send_connection_ack(websocket, project_id, last_event_id=last_event_id)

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
        logger.debug("ws.client_disconnected", extra={"project_id": project_id})
    except RuntimeError as e:
        if _is_expected_disconnect(e):
            logger.debug("ws.client_disconnected", extra={"project_id": project_id})
        else:
            logger.error(
                "ws.runtime_error",
                extra={
                    "project_id": project_id,
                    "error_type": type(e).__name__,
                    "error_msg": str(e),
                },
            )
    except Exception as e:
        if _is_expected_disconnect(e):
            logger.debug("ws.client_disconnected", extra={"project_id": project_id})
        else:
            logger.error(
                "ws.error",
                extra={
                    "project_id": project_id,
                    "error_type": type(e).__name__,
                    "error_msg": str(e),
                },
            )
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
    await websocket_endpoint(websocket, project_id, user_id)


def _extract_bearer_token(websocket: WebSocket) -> str | None:
    # Prefer Authorization header over query params for security
    auth_header = websocket.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1]
    # Fallback to query param (deprecated - clients should send via auth message)
    token = websocket.query_params.get("token")
    if token:
        logger.debug("WebSocket auth via query param (deprecated)")
        return token
    return None


async def _wait_for_auth_message(websocket: WebSocket, project_id: str) -> str | None:
    """Wait for an auth message frame containing the token."""
    try:
        data = await asyncio.wait_for(websocket.receive_text(), timeout=10.0)
        message = json.loads(data)
        if message.get("type") == "auth" and isinstance(message.get("token"), str):
            return message["token"]
        logger.warning("WebSocket auth: expected auth message", extra={"project_id": project_id})
        return None
    except (asyncio.TimeoutError, json.JSONDecodeError, Exception) as e:
        logger.warning(
            "WebSocket auth message failed",
            extra={"project_id": project_id, "error": str(e)},
        )
        return None


async def authenticate_websocket(
    websocket: WebSocket, project_id: str, user_id: str | None
) -> tuple[str | None, bool]:
    """Returns (user_id, already_accepted) tuple."""
    token = _extract_bearer_token(websocket)
    _ = user_id
    already_accepted = False

    if not token:
        # Accept connection first, then wait for auth message frame
        await websocket.accept()
        already_accepted = True
        token = await _wait_for_auth_message(websocket, project_id)

    if not token:
        logger.warning("WebSocket auth failed: missing token", extra={"project_id": project_id})
        if already_accepted:
            await websocket.close(code=1008, reason="Authentication required")
        else:
            await websocket.accept()
            await websocket.close(code=1008, reason="Authentication required")
        return None, already_accepted

    try:
        payload = await get_supabase().get_user(token)
    except Exception:
        logger.warning("WebSocket auth failed: invalid token", extra={"project_id": project_id})
        if already_accepted:
            await websocket.close(code=1008, reason="Invalid token")
        else:
            await websocket.accept()
            await websocket.close(code=1008, reason="Invalid token")
        return None, already_accepted

    resolved_user_id = payload.get("id")
    if not resolved_user_id:
        logger.warning("WebSocket auth failed: missing user id", extra={"project_id": project_id})
        if already_accepted:
            await websocket.close(code=1008, reason="Invalid token payload")
        else:
            await websocket.accept()
            await websocket.close(code=1008, reason="Invalid token payload")
        return None, already_accepted

    update_request_context(access_token=token, user_id=str(resolved_user_id))

    try:
        await ensure_project_access(UUID(project_id), UUID(str(resolved_user_id)))
    except Exception:
        logger.warning(
            "WebSocket auth failed: project access denied",
            extra={"project_id": project_id, "user_id": str(resolved_user_id)},
        )
        if already_accepted:
            await websocket.close(code=1008, reason="Access denied")
        else:
            await websocket.accept()
            await websocket.close(code=1008, reason="Access denied")
        return None, already_accepted

    return str(resolved_user_id), already_accepted


async def send_connection_ack(
    websocket: WebSocket,
    project_id: str,
    *,
    last_event_id: int | None = None,
) -> None:
    await manager.send_personal_message(
        {
            "type": "connection_ack",
            "project_id": project_id,
            "message": "Connected to project updates",
        },
        websocket,
    )
    # Replay any buffered events that occurred before this client connected
    buffered = manager.get_buffer(project_id, last_event_id=last_event_id)
    for event in buffered:
        await manager.send_personal_message(event, websocket)
    if buffered:
        logger.info(
            "ws.replayed_buffer",
            extra={"project_id": project_id, "events": len(buffered)},
        )


async def message_handler(websocket: WebSocket, project_id: str) -> None:
    while True:
        try:
            data = await asyncio.wait_for(
                websocket.receive_text(),
                timeout=HEARTBEAT_TIMEOUT,
            )

            try:
                message = json.loads(data)
                await handle_message(websocket, project_id, message)
            except json.JSONDecodeError:
                logger.warning("WebSocket invalid JSON payload", extra={"project_id": project_id})
                await manager.send_personal_message(
                    {"type": "error", "message": "Invalid JSON format"},
                    websocket,
                )

        except asyncio.TimeoutError:
            logger.warning("ws.timeout", extra={"project_id": project_id})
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
    logger.debug("ws.message", extra={"project_id": project_id, "message_type": message_type})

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
