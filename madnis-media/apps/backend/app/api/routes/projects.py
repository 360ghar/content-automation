import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import CurrentUserId, Pagination
from app.core.config import settings
from app.db import (
    AssetRepository,
    ProjectRepository,
    ShotRepository,
    get_asset_repository,
    get_project_repository,
    get_shot_repository,
)
from app.models import MasterScript, ProjectGenerationConfig, ProjectStatus
from app.modules.projects.schemas import (
    ProjectConfigDefaultsResponse,
    ProjectConfigResponse,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectListItemResponse,
    ProjectListResponse,
    ProjectResponse,
    ProjectStatsResponse,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])
logger = logging.getLogger(__name__)


def _project_preferences(project: dict | None = None) -> dict[str, object]:
    preferences = project.get("user_preferences") if isinstance(project, dict) else None
    return dict(preferences) if isinstance(preferences, dict) else {}


def _project_generation_config_from_preferences(
    preferences: dict[str, object] | None = None,
) -> ProjectGenerationConfig:
    values = preferences or {}
    return ProjectGenerationConfig(
        aspect_ratio=values.get("aspect_ratio", "16:9"),
        target_resolution=values.get("target_resolution") or values.get("resolution") or "1080p",
        frame_rate=values.get("frame_rate", 24),
        target_duration=values.get("target_duration"),
        target_stage=values.get("target_stage", "assembly"),
        skip_audio=values.get("skip_audio", False),
        qc_required=values.get("qc_required", settings.PROJECT_DEFAULT_QC_REQUIRED),
        require_approval=values.get(
            "require_approval",
            settings.PROJECT_DEFAULT_REQUIRE_APPROVAL,
        ),
    )


def _project_generation_config(project: dict | None = None) -> ProjectGenerationConfig:
    return _project_generation_config_from_preferences(_project_preferences(project))


def _project_generation_config_from_create_request(
    request: ProjectCreate,
) -> ProjectGenerationConfig:
    return ProjectGenerationConfig(
        aspect_ratio=request.aspect_ratio,
        target_resolution=request.resolution,
        frame_rate=request.frame_rate,
        target_duration=request.target_duration,
        target_stage=request.target_stage,
        skip_audio=request.skip_audio,
        qc_required=request.qc_required,
        require_approval=request.require_approval,
    )


def _merge_project_generation_config(
    existing: ProjectGenerationConfig,
    update: ProjectUpdate,
) -> ProjectGenerationConfig:
    return ProjectGenerationConfig(
        aspect_ratio=update.aspect_ratio or existing.aspect_ratio,
        target_resolution=update.resolution or existing.target_resolution,
        frame_rate=update.frame_rate or existing.frame_rate,
        target_duration=(
            update.target_duration
            if update.target_duration is not None
            else existing.target_duration
        ),
        target_stage=update.target_stage or existing.target_stage,
        skip_audio=update.skip_audio if update.skip_audio is not None else existing.skip_audio,
        qc_required=update.qc_required if update.qc_required is not None else existing.qc_required,
        require_approval=(
            update.require_approval
            if update.require_approval is not None
            else existing.require_approval
        ),
    )


def _has_project_generation_config_update(update: ProjectUpdate) -> bool:
    return any(
        value is not None
        for value in (
            update.aspect_ratio,
            update.resolution,
            update.frame_rate,
            update.target_duration,
            update.target_stage,
            update.skip_audio,
            update.qc_required,
            update.require_approval,
        )
    )


def _project_preferences_from_config(
    config: ProjectGenerationConfig,
    existing_preferences: dict[str, object] | None = None,
) -> dict[str, object]:
    values = dict(existing_preferences or {})
    values.update(config.model_dump(exclude_none=True))
    values.pop("resolution", None)
    return values


def _to_project_response(project: dict) -> ProjectResponse:
    config = _project_generation_config(project)
    return ProjectResponse(
        id=UUID(str(project["id"])),
        name=project["name"],
        description=project.get("description"),
        status=ProjectStatus(project["status"]),
        owner_id=UUID(str(project["owner_id"])),
        config=ProjectConfigResponse(**config.model_dump()),
        created_at=project["created_at"],
        updated_at=project["updated_at"],
    )


def _to_project_list_item_response(project: dict) -> ProjectListItemResponse:
    return ProjectListItemResponse(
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

    config = _project_generation_config(project)
    return ProjectDetailResponse(
        id=UUID(str(project["id"])),
        name=project["name"],
        description=project.get("description"),
        status=ProjectStatus(project["status"]),
        owner_id=UUID(str(project["owner_id"])),
        master_script=master_script,
        config=ProjectConfigResponse(**config.model_dump()),
        created_at=project["created_at"],
        updated_at=project["updated_at"],
    )


@router.get("/default-config", response_model=ProjectConfigDefaultsResponse)
async def get_project_default_config() -> ProjectConfigDefaultsResponse:
    config = _project_generation_config_from_preferences()
    return ProjectConfigDefaultsResponse(config=ProjectConfigResponse(**config.model_dump()))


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
        items=[_to_project_list_item_response(project) for project in user_projects],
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
    config = _project_generation_config_from_create_request(request)
    user_preferences = _project_preferences_from_config(config)

    project = await project_repo.create_project(
        user_id=current_user_id,
        name=request.name,
        description=request.description,
        master_script=request.metadata.model_dump() if request.metadata else None,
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
    existing_project = await _get_project_for_user(project_id, current_user_id, project_repo)
    existing_preferences = _project_preferences(existing_project)
    existing_config = _project_generation_config_from_preferences(existing_preferences)

    user_preferences: dict[str, object] | None = None
    if _has_project_generation_config_update(request):
        merged_config = _merge_project_generation_config(existing_config, request)
        user_preferences = _project_preferences_from_config(
            merged_config,
            existing_preferences=existing_preferences,
        )

    project = await project_repo.update_project(
        project_id=project_id,
        name=request.name,
        description=request.description,
        status_value=request.status.value if request.status else None,
        master_script=request.metadata.model_dump() if request.metadata else None,
        user_preferences=user_preferences,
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

    shot_stats = await shot_repo.get_project_stats(project_id)
    asset_stats = await asset_repo.get_project_stats(project_id)

    total_shots = shot_stats["total_shots"]
    completed_shots = shot_stats["completed_shots"]
    total_assets = asset_stats["total_assets"]
    approved_assets = asset_stats["approved_assets"]
    duration_seconds = shot_stats["duration_seconds"]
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
        description=source_project.get("description"),
        master_script=source_project.get("master_script"),
        user_preferences=source_project.get("user_preferences"),
    )

    duplicate = await project_repo.update_project(
        UUID(str(duplicate["id"])),
        status_value=ProjectStatus.draft.value,
    )

    logger.info("Project duplicated", extra={"source_project_id": str(project_id)})
    return _to_project_response(duplicate)
