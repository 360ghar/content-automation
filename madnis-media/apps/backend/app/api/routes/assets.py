import logging
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote
from uuid import UUID

import aiofiles
import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId, Pagination
from app.api.routes.access import ensure_project_access
from app.core.config import settings
from app.db import AssetRepository, ProjectRepository, get_asset_repository, get_project_repository
from app.models import AssetType, GenerationStatus
from app.pipeline.orchestrator import sync_pipeline_asset_replacement

router = APIRouter()
logger = logging.getLogger(__name__)

# Magic byte signatures for common file types
MAGIC_BYTES: dict[bytes, set[str]] = {
    b"\x89PNG\r\n\x1a\n": {"image/png"},
    b"\xff\xd8\xff": {"image/jpeg"},
    b"GIF87a": {"image/gif"},
    b"GIF89a": {"image/gif"},
    b"RIFF": {"audio/wav", "video/webm", "audio/webm"},
    b"\x00\x00\x00": {"video/mp4", "audio/mp4"},  # ftyp box prefix
    b"\x1a\x45\xdf\xa3": {"video/webm", "audio/webm"},  # EBML/WebM
    b"%PDF": {"application/pdf"},
    b"\x00\x00\x01": {"video/mpeg"},
    b"ftyp": {"video/mp4", "video/quicktime"},  # Appears at offset 4
}

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024
ALLOWED_UPLOAD_CONTENT_TYPES = {
    "application/json",
    "application/octet-stream",
    "application/pdf",
    "audio/aac",
    "audio/flac",
    "audio/mp4",
    "audio/mpeg",
    "audio/ogg",
    "audio/wav",
    "audio/webm",
    "audio/x-wav",
    "image/gif",
    "image/jpeg",
    "image/png",
    "image/webp",
    "text/plain",
    "video/mp4",
    "video/quicktime",
    "video/webm",
}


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

    storage_base = Path(settings.STORAGE_PATH).resolve()

    if file_url.startswith("file://"):
        file_path = Path(file_url.removeprefix("file://"))
    elif file_url.startswith("/"):
        file_path = Path(file_url)
    elif file_url.startswith("http://") or file_url.startswith("https://"):
        return None
    else:
        file_path = storage_base / file_url

    resolved = file_path.resolve()
    if not resolved.is_relative_to(storage_base):
        logger.warning(
            "Path traversal attempt blocked",
            extra={"file_url": file_url, "resolved": str(resolved)},
        )
        return None

    if resolved.exists() and resolved.is_file():
        return resolved
    return None


def _normalize_upload_filename(filename: str | None) -> str:
    if not filename:
        return "upload.bin"
    # Decode URL-encoded characters before sanitization to prevent path traversal
    # e.g. %2e%2e%2f -> ../
    decoded = unquote(filename)
    # Get just the filename without directory components
    cleaned = Path(decoded).name.strip()
    # Additional sanitization: remove any remaining path separators and null bytes
    cleaned = cleaned.replace("/", "_").replace("\\", "_").replace("\x00", "")
    # Remove leading dots to prevent hidden files
    cleaned = cleaned.lstrip(".")
    return cleaned or "upload.bin"


def _validate_upload_content_type(upload: UploadFile) -> str:
    content_type = (upload.content_type or "application/octet-stream").lower()
    if content_type not in ALLOWED_UPLOAD_CONTENT_TYPES:
        logger.warning(
            "Upload rejected due to unsupported content type",
            extra={"content_type": content_type, "upload_filename": upload.filename},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file content type",
        )
    return content_type


def _validate_file_magic_bytes(file_path: Path, claimed_content_type: str) -> bool:
    """Validate that file magic bytes match the claimed content type.

    Returns True if validation passes or if no validation is available for the type.
    Rejects files whose signature does not match the claimed content type.
    """
    try:
        with open(file_path, "rb") as f:
            header = f.read(32)  # Read enough bytes for most signatures

        if len(header) < 2:
            return True  # Too small to validate

        # Check for exact magic byte matches
        for magic, valid_types in MAGIC_BYTES.items():
            if header.startswith(magic):
                if claimed_content_type in valid_types:
                    return True
                # ftyp check at offset 4 for MP4/MOV
                if magic == b"ftyp" and len(header) > 8:
                    pass  # Already checked above

        # Special check for ftyp at offset 4 (MP4/MOV)
        if len(header) >= 8 and header[4:8] == b"ftyp":
            if claimed_content_type in {"video/mp4", "video/quicktime", "audio/mp4"}:
                return True

        logger.warning(
            "File magic bytes don't match claimed content type",
            extra={
                "file_path": str(file_path),
                "claimed_type": claimed_content_type,
                "header_hex": header[:16].hex() if header else None,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Invalid file signature",
        )

    except Exception as e:
        if isinstance(e, HTTPException):
            raise
        logger.warning(
            "Failed to validate file magic bytes",
            extra={"file_path": str(file_path), "error": str(e)},
        )
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Invalid file signature",
        ) from e


async def _write_upload_to_storage(upload: UploadFile, target_file: Path) -> int:
    bytes_written = 0
    try:
        async with aiofiles.open(target_file, "wb") as destination:
            while chunk := await upload.read(UPLOAD_CHUNK_BYTES):
                bytes_written += len(chunk)
                if bytes_written > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=f"Uploaded file exceeds the {MAX_UPLOAD_BYTES} byte limit",
                    )
                await destination.write(chunk)
    except Exception:
        if target_file.exists():
            target_file.unlink()
        raise
    finally:
        await upload.close()
    return bytes_written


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
        status_value = status.value
        status_groups = {
            "approved": {"approved", "complete", "completed"},
            "complete": {"approved", "complete", "completed"},
            "completed": {"approved", "complete", "completed"},
            "generating": {"generating", "regenerating", "running"},
            "regenerating": {"generating", "regenerating", "running"},
        }
        allowed_statuses = status_groups.get(status_value, {status_value})
        assets = [asset for asset in assets if str(asset.get("status")) in allowed_statuses]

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

    content_type = _validate_upload_content_type(file)
    storage_dir = Path(settings.STORAGE_PATH) / "uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)
    filename = _normalize_upload_filename(file.filename)
    target_file = storage_dir / f"{asset_id}_{filename}"
    bytes_written = await _write_upload_to_storage(file, target_file)
    logger.debug(
        "Upload content stored",
        extra={"asset_id": str(asset_id), "bytes": bytes_written, "content_type": content_type},
    )

    try:
        updated = await asset_repo.update_asset(
            asset_id,
            {
                "file_url": str(target_file),
                "status": GenerationStatus.completed.value,
                "metadata": {
                    "bytes": bytes_written,
                    "content_type": content_type,
                    "filename": filename,
                },
            },
        )
    except Exception:
        logger.error(
            "Failed to update asset record after upload",
            extra={"asset_id": str(asset_id)},
        )
        raise

    await sync_pipeline_asset_replacement(
        UUID(str(asset["project_id"])),
        asset_id=str(asset_id),
        file_url=str(target_file),
        metadata={
            "bytes": bytes_written,
            "content_type": content_type,
            "filename": filename,
            "manual_upload": True,
        },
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

    content_type = _validate_upload_content_type(file)
    storage_dir = Path(settings.STORAGE_PATH) / "uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)
    filename = _normalize_upload_filename(file.filename)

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
        metadata={"content_type": content_type, "filename": filename},
    )

    asset_id = UUID(str(created["id"]))
    target_file = storage_dir / f"{asset_id}_{filename}"
    try:
        bytes_written = await _write_upload_to_storage(file, target_file)
    except HTTPException:
        await asset_repo.update_asset(asset_id, {"status": GenerationStatus.failed.value})
        raise
    except (IOError, OSError) as e:
        logger.error(
            "Failed to write upload to storage",
            extra={"asset_id": str(asset_id), "error": str(e)},
        )
        await asset_repo.update_asset(asset_id, {"status": GenerationStatus.failed.value})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store uploaded file",
        ) from e

    # Validate magic bytes match claimed content type BEFORE marking complete.
    # If validation fails, clean up the orphaned file and mark the asset failed.
    try:
        _validate_file_magic_bytes(target_file, content_type)
    except Exception:
        if target_file.exists():
            try:
                target_file.unlink()
            except OSError:
                pass
        await asset_repo.update_asset(asset_id, {"status": GenerationStatus.failed.value})
        raise

    created = await asset_repo.update_asset(
        asset_id,
        {
            "file_url": str(target_file),
            "status": GenerationStatus.completed.value,
            "metadata": {
                "bytes": bytes_written,
                "content_type": content_type,
                "filename": filename,
            },
        },
    )

    await sync_pipeline_asset_replacement(
        project_id,
        asset_id=str(asset_id),
        file_url=str(target_file),
        metadata={
            "bytes": bytes_written,
            "content_type": content_type,
            "filename": filename,
            "manual_upload": True,
        },
    )

    logger.info(
        "Project asset upload completed",
        extra={"project_id": str(project_id), "asset_id": str(asset_id)},
    )
    return UploadResponse(
        asset=_to_asset_response(created),
        upload_url=str(target_file),
    )


@router.get("/assets/{asset_id}/download", response_model=None)
async def download_asset(
    asset_id: UUID,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> FileResponse | StreamingResponse:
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

    # Handle remote URLs by streaming the content through the backend
    if file_url.startswith("http://") or file_url.startswith("https://"):
        try:
            async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
                response = await client.get(file_url)
                response.raise_for_status()
        except httpx.HTTPError as e:
            logger.warning(
                "Failed to fetch remote asset URL",
                extra={"asset_id": str(asset_id), "file_url": file_url, "error": str(e)},
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to fetch remote asset file",
            )
        content_type = response.headers.get("content-type", "application/octet-stream")
        filename = asset.get("metadata", {}).get("filename") or f"asset_{asset_id}"

        def _stream_remote():
            yield response.content

        return StreamingResponse(
            _stream_remote(),
            media_type=content_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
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
