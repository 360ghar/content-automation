import logging
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId, Pagination
from app.api.routes.access import ensure_project_access
from app.core.config import settings
from app.db import AssetRepository, ProjectRepository, get_asset_repository, get_project_repository
from app.models import AssetType, GenerationStatus
from app.pipeline.orchestrator import sync_pipeline_asset_replacement

router = APIRouter()
logger = logging.getLogger(__name__)


class AssetResponse(BaseModel):
    id: UUID
    project_id: UUID
    asset_type: AssetType
    status: GenerationStatus
    file_url: str | None
    thumbnail_url: str | None
    metadata: dict[str, Any]
    shot_id: str | None
    character_id: str | None
    location_id: str | None
    created_at: datetime
    updated_at: datetime


class AssetListResponse(BaseModel):
    items: list[AssetResponse]
    total: int
    page: int
    page_size: int


class ApproveAssetRequest(BaseModel):
    notes: str | None = None


class RegenerateAssetRequest(BaseModel):
    reason: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class MessageResponse(BaseModel):
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class UploadResponse(BaseModel):
    asset: AssetResponse
    upload_url: str


def _to_asset_response(asset: dict[str, Any]) -> AssetResponse:
    return AssetResponse(
        id=UUID(str(asset["id"])),
        project_id=UUID(str(asset["project_id"])),
        asset_type=AssetType(asset["asset_type"]),
        status=GenerationStatus(asset["status"]),
        file_url=asset.get("file_url"),
        thumbnail_url=asset.get("thumbnail_url"),
        metadata=asset.get("metadata", {}),
        shot_id=asset.get("shot_id"),
        character_id=asset.get("character_id"),
        location_id=asset.get("location_id"),
        created_at=asset["created_at"],
        updated_at=asset["updated_at"],
    )


async def _check_project_access(
    project_id: UUID,
    user_id: UUID,
    project_repo: ProjectRepository,
) -> None:
    logger.debug(
        "Validating asset project access",
        extra={"project_id": str(project_id), "user_id": str(user_id)},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)


async def _get_asset_or_404(asset_id: UUID, asset_repo: AssetRepository) -> dict[str, Any]:
    logger.debug("Fetching asset", extra={"asset_id": str(asset_id)})
    asset = await asset_repo.get_by_id(asset_id)
    if asset is None:
        logger.warning("Asset not found", extra={"asset_id": str(asset_id)})
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


def _resolve_download_path(file_url: str) -> Path | None:
    if not file_url:
        return None

    if file_url.startswith("file://"):
        file_path = Path(file_url.removeprefix("file://"))
    elif file_url.startswith("/"):
        file_path = Path(file_url)
    elif file_url.startswith("http://") or file_url.startswith("https://"):
        return None
    else:
        file_path = Path(settings.STORAGE_PATH) / file_url

    if file_path.exists() and file_path.is_file():
        return file_path
    return None


@router.get("/projects/{project_id}/assets", response_model=AssetListResponse)
async def list_assets(
    project_id: UUID,
    current_user_id: CurrentUserId,
    pagination: Pagination,
    asset_type: AssetType | None = None,
    status: GenerationStatus | None = None,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> AssetListResponse:
    logger.info(
        "Listing assets", extra={"project_id": str(project_id), "user_id": str(current_user_id)}
    )
    await _check_project_access(project_id, current_user_id, project_repo)
    assets = await asset_repo.get_by_project(
        project_id,
        asset_type=asset_type.value if asset_type else None,
    )

    if status:
        assets = [asset for asset in assets if asset.get("status") == status.value]

    total = len(assets)
    start = pagination.offset
    end = start + pagination.page_size

    logger.info(
        "Assets listed",
        extra={"project_id": str(project_id), "count": total, "page": pagination.page},
    )
    return AssetListResponse(
        items=[_to_asset_response(asset) for asset in assets[start:end]],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/assets/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: UUID,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> AssetResponse:
    logger.info(
        "Fetching asset", extra={"asset_id": str(asset_id), "user_id": str(current_user_id)}
    )
    asset = await _get_asset_or_404(asset_id, asset_repo)
    await _check_project_access(UUID(str(asset["project_id"])), current_user_id, project_repo)
    logger.debug("Asset fetched", extra={"asset_id": str(asset_id)})
    return _to_asset_response(asset)


@router.post("/assets/{asset_id}/approve", response_model=MessageResponse)
async def approve_asset(
    asset_id: UUID,
    request: ApproveAssetRequest,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Approving asset", extra={"asset_id": str(asset_id), "user_id": str(current_user_id)}
    )
    asset = await _get_asset_or_404(asset_id, asset_repo)
    await _check_project_access(UUID(str(asset["project_id"])), current_user_id, project_repo)

    await asset_repo.approve(asset_id)
    logger.info("Asset approved", extra={"asset_id": str(asset_id)})

    return MessageResponse(
        message="Asset approved",
        data={"asset_id": str(asset_id), "notes": request.notes},
    )


@router.post("/assets/{asset_id}/regenerate", response_model=MessageResponse)
async def regenerate_asset(
    asset_id: UUID,
    request: RegenerateAssetRequest,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Regenerating asset", extra={"asset_id": str(asset_id), "user_id": str(current_user_id)}
    )
    asset = await _get_asset_or_404(asset_id, asset_repo)
    await _check_project_access(UUID(str(asset["project_id"])), current_user_id, project_repo)

    await asset_repo.update_asset(asset_id, {"status": GenerationStatus.generating.value})
    logger.info("Asset regeneration started", extra={"asset_id": str(asset_id)})

    return MessageResponse(
        message="Asset regeneration started",
        data={
            "asset_id": str(asset_id),
            "reason": request.reason,
            "parameters": request.parameters,
        },
    )


@router.post("/assets/{asset_id}/upload", response_model=AssetResponse)
async def upload_asset(
    asset_id: UUID,
    file: UploadFile,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> AssetResponse:
    logger.info(
        "Uploading asset file",
        extra={
            "asset_id": str(asset_id),
            "user_id": str(current_user_id),
            "upload_filename": file.filename,
        },
    )
    asset = await _get_asset_or_404(asset_id, asset_repo)
    await _check_project_access(UUID(str(asset["project_id"])), current_user_id, project_repo)

    content = await file.read()
    logger.debug("Read upload content", extra={"asset_id": str(asset_id), "bytes": len(content)})
    storage_dir = Path(settings.STORAGE_PATH) / "uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)
    target_file = storage_dir / f"{asset_id}_{file.filename or 'upload.bin'}"
    target_file.write_bytes(content)

    updated = await asset_repo.update_asset(
        asset_id,
        {
            "file_url": str(target_file),
            "status": GenerationStatus.complete.value,
            "metadata": {"filename": file.filename},
        },
    )

    await sync_pipeline_asset_replacement(
        UUID(str(asset["project_id"])),
        asset_id=str(asset_id),
        file_url=str(target_file),
        metadata={"filename": file.filename, "manual_upload": True},
    )

    logger.info(
        "Asset upload completed", extra={"asset_id": str(asset_id), "path": str(target_file)}
    )
    return _to_asset_response(updated)


@router.post("/projects/{project_id}/assets/{asset_id}/upload", response_model=AssetResponse)
async def upload_asset_scoped(
    project_id: UUID,
    asset_id: UUID,
    file: UploadFile,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> AssetResponse:
    logger.info(
        "Uploading scoped asset file",
        extra={
            "project_id": str(project_id),
            "asset_id": str(asset_id),
            "user_id": str(current_user_id),
        },
    )
    await _check_project_access(project_id, current_user_id, project_repo)
    asset = await _get_asset_or_404(asset_id, asset_repo)
    if str(asset.get("project_id")) != str(project_id):
        logger.warning(
            "Scoped asset upload project mismatch",
            extra={"project_id": str(project_id), "asset_project_id": str(asset.get("project_id"))},
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return await upload_asset(
        asset_id,
        file,
        current_user_id,
        asset_repo=asset_repo,
        project_repo=project_repo,
    )


@router.post("/projects/{project_id}/assets/upload", response_model=UploadResponse)
async def upload_asset_for_project(
    project_id: UUID,
    file: UploadFile,
    current_user_id: CurrentUserId,
    type: str = Form(default="image"),
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> UploadResponse:
    logger.info(
        "Uploading new project asset",
        extra={
            "project_id": str(project_id),
            "user_id": str(current_user_id),
            "upload_filename": file.filename,
        },
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    content = await file.read()
    logger.debug(
        "Read project upload content", extra={"project_id": str(project_id), "bytes": len(content)}
    )
    storage_dir = Path(settings.STORAGE_PATH) / "uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)

    try:
        asset_type = AssetType(type)
    except ValueError:
        logger.warning("Invalid asset type provided, defaulting to image", extra={"type": type})
        asset_type = AssetType.image

    # Create record first to get persisted id
    created = await asset_repo.create_asset(
        project_id=project_id,
        asset_type=asset_type.value,
        status=GenerationStatus.generating.value,
        metadata={"filename": file.filename},
    )

    asset_id = UUID(str(created["id"]))
    target_file = storage_dir / f"{asset_id}_{file.filename or 'upload.bin'}"
    target_file.write_bytes(content)

    created = await asset_repo.update_asset(
        asset_id,
        {
            "file_url": str(target_file),
            "status": GenerationStatus.complete.value,
        },
    )

    await sync_pipeline_asset_replacement(
        project_id,
        asset_id=str(asset_id),
        file_url=str(target_file),
        metadata={"filename": file.filename, "manual_upload": True},
    )

    logger.info(
        "Project asset upload completed",
        extra={"project_id": str(project_id), "asset_id": str(asset_id)},
    )
    return UploadResponse(
        asset=_to_asset_response(created),
        upload_url=str(target_file),
    )


@router.get("/assets/{asset_id}/download")
async def download_asset(
    asset_id: UUID,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> FileResponse:
    logger.info(
        "Downloading asset", extra={"asset_id": str(asset_id), "user_id": str(current_user_id)}
    )
    asset = await _get_asset_or_404(asset_id, asset_repo)
    await _check_project_access(UUID(str(asset["project_id"])), current_user_id, project_repo)

    file_url = asset.get("file_url")
    if not file_url:
        logger.warning("Asset has no file_url", extra={"asset_id": str(asset_id)})
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No file available for download",
        )

    file_path = _resolve_download_path(file_url)
    if file_path is None:
        logger.warning(
            "Asset file path not found in storage",
            extra={"asset_id": str(asset_id), "file_url": file_url},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset file not found in storage",
        )

    logger.info("Asset download ready", extra={"asset_id": str(asset_id), "path": str(file_path)})
    return FileResponse(
        path=file_path,
        media_type="application/octet-stream",
        filename=file_path.name,
    )
