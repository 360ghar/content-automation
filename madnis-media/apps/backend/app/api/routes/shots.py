import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId, Pagination
from app.api.routes.access import ensure_project_access
from app.db import ProjectRepository, ShotRepository, get_project_repository, get_shot_repository
from app.models import GenerationStatus, ShotDefinition, ShotType

router = APIRouter()
logger = logging.getLogger(__name__)


class ShotResponse(BaseModel):
    id: str
    project_id: UUID
    shot_id: str
    shot_type: ShotType
    duration_seconds: float
    camera_movement: str | None
    characters_present: list[str]
    location_id: str | None
    action_description: str | None
    status: GenerationStatus
    order_index: int
    file_url: str | None = None
    created_at: str
    updated_at: str


class ShotDetailResponse(BaseModel):
    id: str
    project_id: UUID
    shot: ShotDefinition
    file_url: str | None = None
    thumbnail_url: str | None = None
    created_at: str
    updated_at: str


class ShotListResponse(BaseModel):
    items: list[ShotResponse]
    total: int
    page: int
    page_size: int


class ShotUpdateRequest(BaseModel):
    duration_seconds: float | None = Field(None, gt=0)
    camera_movement: str | None = None
    action_description: str | None = None
    order_index: int | None = Field(None, ge=0)


class RegenerateShotRequest(BaseModel):
    reason: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class MessageResponse(BaseModel):
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


async def _check_project_access(
    project_id: UUID,
    user_id: UUID,
    project_repo: ProjectRepository,
) -> None:
    logger.debug(
        "Validating shot project access",
        extra={"project_id": str(project_id), "user_id": str(user_id)},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)


def _to_shot_response(shot: dict[str, Any]) -> ShotResponse:
    return ShotResponse(
        id=str(shot["id"]),
        project_id=UUID(str(shot["project_id"])),
        shot_id=shot["shot_id"],
        shot_type=ShotType(shot["shot_type"]),
        duration_seconds=float(shot["duration_seconds"]),
        camera_movement=shot.get("camera_movement"),
        characters_present=shot.get("characters_present", []),
        location_id=shot.get("location_id"),
        action_description=shot.get("action_description"),
        status=GenerationStatus(shot.get("status", GenerationStatus.pending.value)),
        order_index=int(shot.get("order_index", 0)),
        file_url=shot.get("file_url"),
        created_at=str(shot.get("created_at")),
        updated_at=str(shot.get("updated_at")),
    )


def _to_shot_detail_response(shot: dict[str, Any]) -> ShotDetailResponse:
    return ShotDetailResponse(
        id=str(shot["id"]),
        project_id=UUID(str(shot["project_id"])),
        shot=ShotDefinition(**shot["shot"]),
        file_url=shot.get("file_url"),
        thumbnail_url=shot.get("thumbnail_url"),
        created_at=str(shot.get("created_at")),
        updated_at=str(shot.get("updated_at")),
    )


async def _get_shot_or_404(shot_id: str, shot_repo: ShotRepository) -> dict[str, Any]:
    logger.debug("Fetching shot", extra={"shot_id": shot_id})
    shot = await shot_repo.get_by_shot_ref(shot_id)
    if shot is None:
        logger.warning("Shot not found", extra={"shot_id": shot_id})
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shot not found")
    return shot


@router.get("/projects/{project_id}/shots", response_model=ShotListResponse)
async def list_shots(
    project_id: UUID,
    current_user_id: CurrentUserId,
    pagination: Pagination,
    status_filter: GenerationStatus | None = None,
    shot_type: ShotType | None = None,
    shot_repo: ShotRepository = Depends(get_shot_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ShotListResponse:
    logger.info(
        "Listing shots", extra={"project_id": str(project_id), "user_id": str(current_user_id)}
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    shots = await shot_repo.get_by_project(project_id)
    if status_filter:
        shots = [shot for shot in shots if shot.get("status") == status_filter.value]
    if shot_type:
        shots = [shot for shot in shots if shot.get("shot_type") == shot_type.value]

    shots.sort(key=lambda row: row.get("order_index", 0))

    total = len(shots)
    start = pagination.offset
    end = start + pagination.page_size

    logger.info(
        "Shots listed",
        extra={"project_id": str(project_id), "count": total, "page": pagination.page},
    )
    return ShotListResponse(
        items=[_to_shot_response(shot) for shot in shots[start:end]],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/shots/{shot_id}", response_model=ShotDetailResponse)
async def get_shot(
    shot_id: str,
    current_user_id: CurrentUserId,
    shot_repo: ShotRepository = Depends(get_shot_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ShotDetailResponse:
    logger.info("Fetching shot", extra={"shot_id": shot_id, "user_id": str(current_user_id)})
    shot = await _get_shot_or_404(shot_id, shot_repo)
    await _check_project_access(UUID(str(shot["project_id"])), current_user_id, project_repo)
    logger.debug("Shot fetched", extra={"shot_id": shot_id})
    return _to_shot_detail_response(shot)


@router.patch("/shots/{shot_id}", response_model=ShotResponse)
async def update_shot(
    shot_id: str,
    request: ShotUpdateRequest,
    current_user_id: CurrentUserId,
    shot_repo: ShotRepository = Depends(get_shot_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ShotResponse:
    logger.info("Updating shot", extra={"shot_id": shot_id, "user_id": str(current_user_id)})
    shot = await _get_shot_or_404(shot_id, shot_repo)
    await _check_project_access(UUID(str(shot["project_id"])), current_user_id, project_repo)

    updates = request.model_dump(exclude_none=True)
    logger.debug(
        "Shot update payload prepared",
        extra={"shot_id": shot_id, "update_keys": sorted(updates.keys())},
    )
    updated = await shot_repo.update_shot(shot_id, updates)
    logger.info("Shot updated", extra={"shot_id": shot_id})
    return _to_shot_response(updated)


@router.post("/shots/{shot_id}/regenerate", response_model=MessageResponse)
async def regenerate_shot(
    shot_id: str,
    request: RegenerateShotRequest,
    current_user_id: CurrentUserId,
    shot_repo: ShotRepository = Depends(get_shot_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info("Regenerating shot", extra={"shot_id": shot_id, "user_id": str(current_user_id)})
    shot = await _get_shot_or_404(shot_id, shot_repo)
    await _check_project_access(UUID(str(shot["project_id"])), current_user_id, project_repo)

    await shot_repo.update_shot(shot_id, {"status": GenerationStatus.generating.value})
    logger.info("Shot regeneration started", extra={"shot_id": shot_id})

    return MessageResponse(
        message="Shot regeneration started",
        data={
            "shot_id": shot_id,
            "reason": request.reason,
            "parameters": request.parameters,
        },
    )
