import asyncio
import json
import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from app.api.deps import CurrentUserId, Pagination
from app.api.routes.access import ensure_project_access
from app.db import ChatRepository, ProjectRepository, get_chat_repository, get_project_repository
from app.models import MessageRole
from app.services.ideation_chat_service import IdeationChatService
from app.utils.websocket import emit_processing_log

router = APIRouter()
logger = logging.getLogger(__name__)


class MessageCreate(BaseModel):
    content: str | None = Field(default=None, max_length=50_000)
    message: str | None = Field(default=None, max_length=50_000)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_content(self) -> "MessageCreate":
        resolved = (self.content or self.message or "").strip()
        if not resolved:
            raise ValueError("content is required")
        self.content = resolved
        return self


class MessageResponse(BaseModel):
    id: str
    project_id: UUID
    role: MessageRole
    content: str
    created_at: datetime
    metadata: dict[str, Any]


class MessageListResponse(BaseModel):
    items: list[MessageResponse]
    total: int
    page: int
    page_size: int


async def _check_project_access(
    project_id: UUID,
    user_id: UUID,
    project_repo: ProjectRepository,
) -> None:
    logger.debug(
        "Validating chat project access",
        extra={"project_id": str(project_id), "user_id": str(user_id)},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)


@router.get("/projects/{project_id}/messages", response_model=MessageListResponse)
async def get_chat_history(
    project_id: UUID,
    current_user_id: CurrentUserId,
    pagination: Pagination,
    chat_repo: ChatRepository = Depends(get_chat_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageListResponse:
    logger.info(
        "Fetching chat history",
        extra={
            "project_id": str(project_id),
            "user_id": str(current_user_id),
            "page": pagination.page,
        },
    )
    await _check_project_access(project_id, current_user_id, project_repo)
    messages = await chat_repo.get_messages(
        project_id,
        limit=pagination.page_size,
        offset=pagination.offset,
    )
    total = await chat_repo.count_by_project(project_id)

    items = [
        MessageResponse(
            id=str(msg["id"]),
            project_id=project_id,
            role=MessageRole(msg["role"]),
            content=msg["content"],
            created_at=msg["created_at"],
            metadata=msg.get("metadata", {}),
        )
        for msg in messages
    ]
    logger.info("Chat history fetched", extra={"project_id": str(project_id), "count": total})
    return MessageListResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("/projects/{project_id}/messages", response_model=MessageResponse)
async def send_message(
    project_id: UUID,
    request: MessageCreate,
    current_user_id: CurrentUserId,
    chat_repo: ChatRepository = Depends(get_chat_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    await _check_project_access(project_id, current_user_id, project_repo)
    logger.info(
        "Received chat message",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    logger.debug("Chat message metadata", extra={"metadata_keys": sorted(request.metadata.keys())})

    await chat_repo.add_message(
        project_id=project_id,
        role=MessageRole.user.value,
        content=request.content or "",
        metadata=request.metadata,
    )

    await emit_processing_log(
        str(project_id),
        "info",
        "Chat message persisted",
        {"user_id": str(current_user_id)},
    )

    service = IdeationChatService(chat_repo)
    logger.debug("Processing chat message", extra={"project_id": str(project_id)})
    result = await service.process_message(project_id, request.content or "")

    ai_response = await chat_repo.add_message(
        project_id=project_id,
        role=MessageRole.assistant.value,
        content=result.assistant_content,
        metadata=result.metadata,
    )

    await emit_processing_log(
        str(project_id),
        "info",
        "Assistant response persisted",
        {"response_type": result.metadata.get("type", "assistant")},
    )

    logger.info(
        "Chat response generated",
        extra={
            "project_id": str(project_id),
            "response_type": result.metadata.get("type", "assistant"),
        },
    )
    return MessageResponse(
        id=str(ai_response["id"]),
        project_id=project_id,
        role=MessageRole(ai_response["role"]),
        content=ai_response["content"],
        created_at=ai_response["created_at"],
        metadata=ai_response.get("metadata", {}),
    )


@router.post("/projects/{project_id}/messages/stream")
async def send_message_stream(
    project_id: UUID,
    request: MessageCreate,
    current_user_id: CurrentUserId,
    chat_repo: ChatRepository = Depends(get_chat_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> StreamingResponse:
    logger.info(
        "Streaming chat message request received",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    logger.info(
        "Stream message received for project %s (content_length=%d)",
        project_id,
        len(request.content or ""),
    )

    await chat_repo.add_message(
        project_id=project_id,
        role=MessageRole.user.value,
        content=request.content or "",
        metadata=request.metadata,
    )

    await emit_processing_log(
        str(project_id),
        "info",
        "Streaming chat message persisted",
        {"user_id": str(current_user_id)},
    )

    try:
        service = IdeationChatService(chat_repo)
        result = await service.process_message(project_id, request.content or "")
        logger.info(
            "Stream message processing complete for project %s (result_type=%s)",
            project_id,
            result.metadata.get("type", "unknown"),
        )
    except Exception as exc:
        error_message = f"Processing failed: {exc}"
        logger.exception(
            "Stream message processing failed for project %s",
            project_id,
        )

        async def error_generator() -> Any:
            error_data = json.dumps({"type": "error", "message": error_message, "done": True})
            yield f"data: {error_data}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(
            error_generator(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
        )

    async def event_generator() -> Any:
        response_text = result.assistant_content
        logger.debug(
            "Streaming response started",
            extra={"project_id": str(project_id), "response_length": len(response_text)},
        )

        # Stream in word-sized chunks for natural reading feel
        words = response_text.split(" ")
        chunk_size = 3
        for i in range(0, len(words), chunk_size):
            chunk = " ".join(words[i : i + chunk_size])
            if i + chunk_size < len(words):
                chunk += " "
            data = json.dumps({"type": "content", "content": chunk, "done": False})
            yield f"data: {data}\n\n"
            await asyncio.sleep(0.03)

        ai_response = await chat_repo.add_message(
            project_id=project_id,
            role=MessageRole.assistant.value,
            content=response_text,
            metadata={**result.metadata, "streamed": True},
        )

        await emit_processing_log(
            str(project_id),
            "info",
            "Streaming assistant response persisted",
            {"response_type": result.metadata.get("type", "assistant")},
        )

        message_event = {
            "type": "message",
            "message": {
                "id": str(ai_response["id"]),
                "project_id": str(project_id),
                "role": "assistant",
                "content": ai_response["content"],
                "metadata": ai_response.get("metadata", {}),
                "created_at": ai_response["created_at"].isoformat()
                if isinstance(ai_response["created_at"], datetime)
                else str(ai_response["created_at"]),
            },
        }
        yield f"data: {json.dumps(message_event)}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'done': True})}\n\n"
        yield "data: [DONE]\n\n"
        logger.info("Streaming response completed", extra={"project_id": str(project_id)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.post("/chat/{project_id}/stream")
async def send_message_stream_alias(
    project_id: UUID,
    request: MessageCreate,
    current_user_id: CurrentUserId,
    chat_repo: ChatRepository = Depends(get_chat_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> StreamingResponse:
    logger.debug("Chat stream alias endpoint invoked", extra={"project_id": str(project_id)})
    return await send_message_stream(
        project_id,
        request,
        current_user_id,
        chat_repo=chat_repo,
        project_repo=project_repo,
    )


@router.delete("/projects/{project_id}/messages", status_code=status.HTTP_204_NO_CONTENT)
async def clear_conversation(
    project_id: UUID,
    current_user_id: CurrentUserId,
    chat_repo: ChatRepository = Depends(get_chat_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> None:
    logger.info(
        "Clearing chat conversation",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)
    await chat_repo.clear_messages(project_id)
    logger.info("Chat conversation cleared", extra={"project_id": str(project_id)})
