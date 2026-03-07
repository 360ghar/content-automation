import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId, Pagination
from app.db import (
    AssetRepository,
    ProjectRepository,
    ShotRepository,
    get_asset_repository,
    get_project_repository,
    get_shot_repository,
)
from app.models import MasterScript, ProjectMetadata, ProjectStatus

router = APIRouter(prefix="/projects", tags=["projects"])
logger = logging.getLogger(__name__)


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    metadata: ProjectMetadata | None = None
    # Pipeline configuration
    aspect_ratio: str = Field(default="16:9", pattern=r"^(16:9|9:16|1:1|4:3)$")
    resolution: str = Field(default="1080p", pattern=r"^(720p|1080p|4k)$")
    frame_rate: int = Field(default=24, ge=24, le=60)
    target_duration: float | None = Field(default=None, gt=0, le=600)
    target_stage: str = Field(
        default="assembly",
        pattern=r"^(scripts|prompts|images|videos|audio|assembly)$",
    )
    skip_audio: bool = False


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: ProjectStatus | None = None
    metadata: ProjectMetadata | None = None


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    status: ProjectStatus
    owner_id: UUID
    created_at: datetime
    updated_at: datetime


class ProjectDetailResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    status: ProjectStatus
    owner_id: UUID
    master_script: MasterScript | None
    collaboration_enabled: bool = False
    collaborators: list[UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ProjectStatsResponse(BaseModel):
    total_shots: int
    completed_shots: int
    total_assets: int
    approved_assets: int
    duration_seconds: float
    progress_percentage: float


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
    page: int
    page_size: int
    pages: int


class MessageResponse(BaseModel):
    message: str


def _to_project_response(project: dict) -> ProjectResponse:
    return ProjectResponse(
        id=UUID(str(project["id"])),
        name=project["name"],
        description=project.get("description"),
        status=ProjectStatus(project["status"]),
        owner_id=UUID(str(project["owner_id"])),
        created_at=project["created_at"],
        updated_at=project["updated_at"],
    )


def _to_project_detail_response(project: dict) -> ProjectDetailResponse:
    master_script = None
    master_script_data = project.get("master_script")
    if isinstance(master_script_data, dict) and master_script_data:
        try:
            master_script = MasterScript(**master_script_data)
        except Exception:
            master_script = None

    return ProjectDetailResponse(
        id=UUID(str(project["id"])),
        name=project["name"],
        description=project.get("description"),
        status=ProjectStatus(project["status"]),
        owner_id=UUID(str(project["owner_id"])),
        master_script=master_script,
        created_at=project["created_at"],
        updated_at=project["updated_at"],
    )


async def _get_project_for_user(
    project_id: UUID,
    current_user_id: UUID,
    project_repo: ProjectRepository,
) -> dict:
    logger.debug(
        "Validating project ownership",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    project = await project_repo.get_by_id(project_id)
    if project is None:
        logger.warning("Project not found", extra={"project_id": str(project_id)})
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if UUID(str(project["owner_id"])) != current_user_id:
        logger.warning(
            "Project access denied",
            extra={"project_id": str(project_id), "user_id": str(current_user_id)},
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    logger.debug("Project ownership validated", extra={"project_id": str(project_id)})
    return project


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    current_user_id: CurrentUserId,
    pagination: Pagination,
    status: ProjectStatus | None = Query(None, description="Filter by status"),
    search: str | None = Query(None, description="Search by name"),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ProjectListResponse:
    logger.info("Listing projects", extra={"user_id": str(current_user_id)})
    status_filter = status.value if status else None
    search_term = search.strip() if search and search.strip() else None
    user_projects = await project_repo.get_by_user(
        current_user_id,
        status_filter=status_filter,
        search=search_term,
        limit=pagination.page_size,
        offset=pagination.offset,
    )
    total = await project_repo.count_by_user(
        current_user_id,
        status_filter=status_filter,
        search=search_term,
    )
    if search_term:
        logger.debug("Applying project search filter", extra={"search": search_term})

    pages = (total + pagination.page_size - 1) // pagination.page_size

    logger.info(
        "Projects listed",
        extra={"user_id": str(current_user_id), "count": total, "page": pagination.page},
    )
    return ProjectListResponse(
        items=[_to_project_response(project) for project in user_projects],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        pages=pages,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    request: ProjectCreate,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ProjectResponse:
    logger.info(
        "Creating project",
        extra={"user_id": str(current_user_id), "project_name": request.name},
    )
    # Build user_preferences from pipeline configuration fields
    user_preferences = {
        "aspect_ratio": request.aspect_ratio,
        "target_resolution": request.resolution,
        "frame_rate": request.frame_rate,
        "target_stage": request.target_stage,
        "skip_audio": request.skip_audio,
    }
    if request.target_duration is not None:
        user_preferences["target_duration"] = request.target_duration

    project = await project_repo.create_project(
        user_id=current_user_id,
        name=request.name,
        description=request.description,
        metadata=request.metadata.model_dump() if request.metadata else None,
        user_preferences=user_preferences,
    )
    logger.info("Project created", extra={"project_id": str(project["id"])})
    return _to_project_response(project)


@router.get("/{project_id}", response_model=ProjectDetailResponse)
async def get_project(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ProjectDetailResponse:
    logger.info(
        "Fetching project details",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    project = await _get_project_for_user(project_id, current_user_id, project_repo)
    logger.debug("Project details fetched", extra={"project_id": str(project_id)})
    return _to_project_detail_response(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    request: ProjectUpdate,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ProjectResponse:
    logger.info(
        "Updating project",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _get_project_for_user(project_id, current_user_id, project_repo)

    project = await project_repo.update_project(
        project_id=project_id,
        name=request.name,
        description=request.description,
        status_value=request.status.value if request.status else None,
        metadata=request.metadata.model_dump() if request.metadata else None,
    )
    logger.info("Project updated", extra={"project_id": str(project_id)})
    return _to_project_response(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> None:
    logger.info(
        "Deleting project",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _get_project_for_user(project_id, current_user_id, project_repo)
    await project_repo.delete(project_id)
    logger.info("Project deleted", extra={"project_id": str(project_id)})


@router.get("/{project_id}/stats", response_model=ProjectStatsResponse)
async def get_project_stats(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    shot_repo: ShotRepository = Depends(get_shot_repository),
    asset_repo: AssetRepository = Depends(get_asset_repository),
) -> ProjectStatsResponse:
    logger.info(
        "Fetching project stats",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _get_project_for_user(project_id, current_user_id, project_repo)

    shots = await shot_repo.get_by_project(project_id)
    assets = await asset_repo.get_by_project(project_id)

    total_shots = len(shots)
    completed_shots = sum(1 for shot in shots if shot.get("status") in {"complete", "completed"})

    total_assets = len(assets)
    approved_assets = sum(
        1 for asset in assets if asset.get("status") in {"approved", "complete", "completed"}
    )

    duration_seconds = sum(float(shot.get("duration_seconds") or 0) for shot in shots)
    progress_percentage = (completed_shots / total_shots * 100) if total_shots else 0.0

    logger.debug(
        "Computed project stats",
        extra={
            "project_id": str(project_id),
            "total_shots": total_shots,
            "total_assets": total_assets,
        },
    )
    return ProjectStatsResponse(
        total_shots=total_shots,
        completed_shots=completed_shots,
        total_assets=total_assets,
        approved_assets=approved_assets,
        duration_seconds=duration_seconds,
        progress_percentage=progress_percentage,
    )


@router.post(
    "/{project_id}/duplicate",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
async def duplicate_project(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ProjectResponse:
    logger.info(
        "Duplicating project",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    source_project = await _get_project_for_user(project_id, current_user_id, project_repo)

    duplicate = await project_repo.create_project(
        user_id=current_user_id,
        name=f"{source_project['name']} (Copy)",
        metadata=source_project.get("master_script"),
    )

    duplicate = await project_repo.update_project(
        UUID(str(duplicate["id"])),
        status_value=ProjectStatus.draft.value,
    )

    logger.info("Project duplicated", extra={"source_project_id": str(project_id)})
    return _to_project_response(duplicate)
