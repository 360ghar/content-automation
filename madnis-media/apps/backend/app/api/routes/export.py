import logging
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId
from app.api.routes.access import ensure_project_access
from app.core.config import settings
from app.db import (
    AssetRepository,
    ExportRepository,
    ProjectRepository,
    ShotRepository,
    get_asset_repository,
    get_export_repository,
    get_pipeline_prompt_repository,
    get_project_repository,
    get_shot_repository,
)
from app.models import GenerationStatus
from app.pipeline.orchestrator import get_pipeline_orchestrator
from app.services.project_export_service import get_export_service
from app.utils.storage import resolve_storage_root

router = APIRouter()
logger = logging.getLogger(__name__)


class ExportRequest(BaseModel):
    format: str = Field(default="mp4", pattern="^(mp4|webm|mov|avi)$")
    resolution: str = Field(default="1080p", pattern="^(720p|1080p|4k)$")
    include_subtitles: bool = Field(default=False)
    subtitle_language: str | None = None


class ExportStatusResponse(BaseModel):
    id: UUID
    project_id: UUID
    status: GenerationStatus
    progress: float
    format: str
    resolution: str
    output_url: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


def _normalize_export_status(status_value: Any) -> GenerationStatus:
    raw_status = str(status_value or "").strip().lower()
    try:
        return GenerationStatus(raw_status)
    except ValueError:
        logger.warning(
            "Unknown export status value received, defaulting to pending",
            extra={"status": raw_status},
        )
        return GenerationStatus.pending


def _to_export_status_response(export_job: dict[str, Any]) -> ExportStatusResponse:
    return ExportStatusResponse(
        id=UUID(str(export_job["id"])),
        project_id=UUID(str(export_job["project_id"])),
        status=_normalize_export_status(export_job.get("status")),
        progress=float(export_job.get("progress") or 0.0),
        format=export_job.get("format") or "mp4",
        resolution=export_job.get("resolution") or "1080p",
        output_url=export_job.get("output_url"),
        error_message=export_job.get("error_message"),
        created_at=export_job["created_at"],
        updated_at=export_job["updated_at"],
    )


def _resolve_download_path(file_url: str) -> Path | None:
    storage_base = Path(settings.STORAGE_PATH).resolve()

    if file_url.startswith("file://"):
        file_path = Path(urlparse(file_url).path)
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


def _context_output_url(context: dict[str, Any], export_key: str) -> str | None:
    candidate = context.get(export_key)
    if isinstance(candidate, str):
        return candidate
    if isinstance(candidate, dict):
        return candidate.get("url") or candidate.get("storage_path")
    return None


async def _check_project_access(
    project_id: UUID,
    user_id: UUID,
    project_repo: ProjectRepository,
) -> None:
    logger.debug(
        "Validating export project access",
        extra={"project_id": str(project_id), "user_id": str(user_id)},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)


async def _get_export_or_404(export_id: UUID, export_repo: ExportRepository) -> dict[str, Any]:
    logger.debug("Fetching export job", extra={"export_id": str(export_id)})
    export_job = await export_repo.get_by_id(export_id)
    if export_job is None:
        logger.warning("Export job not found", extra={"export_id": str(export_id)})
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export job not found")
    return export_job


@router.post(
    "/projects/{project_id}/export",
    response_model=ExportStatusResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_export(
    project_id: UUID,
    request: ExportRequest,
    current_user_id: CurrentUserId,
    export_repo: ExportRepository = Depends(get_export_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ExportStatusResponse:
    logger.info(
        "Starting export",
        extra={
            "project_id": str(project_id),
            "user_id": str(current_user_id),
            "format": request.format,
        },
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    # Attempt to resolve the output URL from the pipeline context so that if
    # the pipeline has already completed we can immediately mark the export as
    # done.  If the pipeline context is unavailable we log a warning and
    # continue — the export record is still created in a pending state so the
    # caller can poll for progress rather than receiving an error.
    output_url: str | None = None
    try:
        pipeline_context = await get_pipeline_orchestrator().get_context(project_id)
        output_url = (
            _context_output_url(pipeline_context, "final_export")
            or _context_output_url(pipeline_context, "color_graded_video")
            or _context_output_url(pipeline_context, "assembled_video")
        )
    except Exception:
        logger.warning(
            "Failed to retrieve pipeline context for export; creating pending export",
            extra={"project_id": str(project_id)},
        )

    if not output_url:
        logger.warning(
            "Export requested but no final video found in pipeline context",
            extra={"project_id": str(project_id)},
        )

    export_data = await export_repo.create_export(
        project_id=project_id,
        format=request.format,
        resolution=request.resolution,
    )
    export_id = UUID(str(export_data["id"]))

    if output_url:
        # Verify the file actually exists before marking the export complete.
        # A stale or deleted file reference should not produce a "complete" export.
        download_path = _resolve_download_path(output_url)
        if download_path is not None:
            export_data = await export_repo.update(
                export_id,
                {
                    "status": GenerationStatus.completed.value,
                    "progress": 1.0,
                    "output_url": output_url,
                    "error_message": None,
                    "format": request.format,
                    "resolution": request.resolution,
                },
            )
        else:
            logger.warning(
                "Pipeline context references a missing output file; "
                "leaving export pending for re-generation",
                extra={"project_id": str(project_id), "output_url": output_url},
            )
            # Resolve the relative storage path for the pending export
            storage_root = resolve_storage_root()
            if output_url.startswith("file://"):
                file_path = Path(urlparse(output_url).path)
            elif output_url.startswith("/"):
                file_path = Path(output_url)
            else:
                file_path = storage_root / output_url
            resolved = file_path.resolve()
            try:
                relative_path = str(resolved.relative_to(storage_root))
            except ValueError:
                relative_path = str(resolved)
            export_data = await export_repo.update(
                export_id,
                {
                    "status": GenerationStatus.pending.value,
                    "progress": 0.0,
                    "output_url": relative_path,
                    "error_message": "Referenced output file not found on disk; "
                    "export pending for re-generation",
                    "format": request.format,
                    "resolution": request.resolution,
                },
            )

    logger.info(
        "Export job created",
        extra={"export_id": str(export_data.get("id")), "project_id": str(project_id)},
    )
    return _to_export_status_response(export_data)


@router.post(
    "/projects/{project_id}/exports",
    response_model=ExportStatusResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_export_alias(
    project_id: UUID,
    request: ExportRequest,
    current_user_id: CurrentUserId,
    export_repo: ExportRepository = Depends(get_export_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ExportStatusResponse:
    logger.debug(
        "Start export alias called",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    return await start_export(
        project_id,
        request,
        current_user_id,
        export_repo=export_repo,
        project_repo=project_repo,
    )


@router.get("/exports/{export_id}/status", response_model=ExportStatusResponse)
async def get_export_status(
    export_id: UUID,
    current_user_id: CurrentUserId,
    export_repo: ExportRepository = Depends(get_export_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> ExportStatusResponse:
    logger.info(
        "Fetching export status",
        extra={"export_id": str(export_id), "user_id": str(current_user_id)},
    )
    export_job = await _get_export_or_404(export_id, export_repo)
    await _check_project_access(UUID(str(export_job["project_id"])), current_user_id, project_repo)
    logger.debug(
        "Export status fetched",
        extra={"export_id": str(export_id), "status": export_job.get("status")},
    )
    return _to_export_status_response(export_job)


@router.get("/exports/{export_id}/download")
async def download_export(
    export_id: UUID,
    current_user_id: CurrentUserId,
    export_repo: ExportRepository = Depends(get_export_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> FileResponse:
    logger.info(
        "Downloading export", extra={"export_id": str(export_id), "user_id": str(current_user_id)}
    )
    export_job = await _get_export_or_404(export_id, export_repo)
    await _check_project_access(UUID(str(export_job["project_id"])), current_user_id, project_repo)

    status_value = export_job.get("status")
    if status_value not in {GenerationStatus.complete.value, GenerationStatus.completed.value}:
        logger.warning(
            "Export not ready for download",
            extra={"export_id": str(export_id), "status": status_value},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Export not ready for download",
        )

    output_url = export_job.get("output_url")
    if not output_url:
        logger.warning("Export output URL missing", extra={"export_id": str(export_id)})
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Export file not found",
        )

    file_path = _resolve_download_path(output_url)
    if file_path is None:
        logger.warning(
            "Export file not found in storage",
            extra={"export_id": str(export_id), "output_url": output_url},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Export file not found in storage",
        )

    filename = f"export_{export_id}.{export_job.get('format', 'mp4')}"
    logger.info(
        "Export download ready", extra={"export_id": str(export_id), "path": str(file_path)}
    )
    return FileResponse(
        path=file_path,
        media_type="video/mp4",
        filename=filename,
    )


@router.post("/projects/{project_id}/export-all")
async def export_all_project_assets(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    asset_repo: AssetRepository = Depends(get_asset_repository),
    shot_repo: ShotRepository = Depends(get_shot_repository),
) -> Response:
    """
    Export all project assets (prompts, images, videos) as a downloadable zip file.

    The zip file includes:
    - creative_brief.json - The original creative brief
    - master_script.json - The complete master script
    - style_guide.json - Visual style guide
    - prompts/ - All generation prompts organized by pipeline phase
      - 01_script_generation/ - Structure and shot expansion prompts
      - 02_asset_generation/ - Character, location, prop prompts
      - 03_shot_prompts/ - Complete shot prompts
      - 04_frame_generation/ - Frame image prompts
      - 05_video_generation/ - Animation prompts
      - 06_audio/ - Dialogue, music, SFX prompts
      - 07_assembly/ - Assembly and color grading configs
    - assets/ - All generated images organized by type
    - shots/ - Per-shot content (prompts, frames, videos, QC history)
    - audio/ - Audio files (dialogue, music, SFX)
    - qc_reports/ - Quality control reports
    - export_manifest.json - List of all items and their status
    - README.md - Instructions on how to use the exported files
    """
    logger.info(
        "Exporting all project assets",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    # Fetch project data
    project = await project_repo.get_by_id(project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # Fetch all related data
    assets = await asset_repo.get_by_project(project_id)
    shots = await shot_repo.get_by_project(project_id)

    # Fetch characters, locations, props from raw tables
    # These are stored in the database but may not have dedicated repositories
    characters = await _fetch_related_entities(project_repo, project_id, "characters")
    locations = await _fetch_related_entities(project_repo, project_id, "locations")
    props = await _fetch_related_entities(project_repo, project_id, "props")

    # Fetch pipeline prompts (all intermediate prompts from all phases)
    pipeline_prompts = await _fetch_pipeline_prompts(project_id)
    pipeline_context = await get_pipeline_orchestrator().get_context(project_id)

    # Create the export
    export_service = get_export_service()
    try:
        zip_path = await export_service.export_project(
            project=project,
            assets=assets,
            shots=shots,
            characters=characters,
            locations=locations,
            props=props,
            pipeline_prompts=pipeline_prompts,
            pipeline_context=pipeline_context,
        )
    except Exception as e:
        logger.exception(
            "Failed to create project export",
            extra={"project_id": str(project_id), "error": str(e)},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create export: {str(e)}",
        )

    # Generate filename
    project_name = project.get("name") or project.get("title", "project")
    sanitized_name = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in project_name)
    sanitized_name = sanitized_name.lower()[:50]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_suffix = uuid4().hex[:8]
    filename = f"{sanitized_name}_{project_id}_{timestamp}_{short_suffix}.zip"

    logger.info(
        "Project export created",
        extra={"project_id": str(project_id), "export_filename": filename},
    )

    def _iter_file_chunks(path: str, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        with open(path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                yield chunk
        # Clean up the temp file after streaming
        try:
            import os
            os.remove(path)
        except OSError:
            pass

    return StreamingResponse(
        _iter_file_chunks(zip_path),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


async def _fetch_related_entities(
    project_repo: ProjectRepository,
    project_id: UUID,
    table_name: str,
) -> list[dict[str, Any]]:
    """Fetch related entities from a table by project_id."""
    try:
        client = project_repo.admin_client
        response = client.table(table_name).select("*").eq("project_id", str(project_id)).execute()
        return response.data or []
    except Exception as e:
        logger.warning(
            f"Failed to fetch {table_name}",
            extra={"project_id": str(project_id), "error": str(e)},
        )
        return []


async def _fetch_pipeline_prompts(project_id: UUID) -> list[dict[str, Any]]:
    """Fetch all pipeline prompts for the project."""
    try:
        prompt_repo = get_pipeline_prompt_repository()
        prompts = await prompt_repo.get_by_project(project_id)
        logger.debug(
            "Fetched pipeline prompts",
            extra={"project_id": str(project_id), "count": len(prompts)},
        )
        return prompts
    except Exception as e:
        logger.warning(
            "Failed to fetch pipeline prompts",
            extra={"project_id": str(project_id), "error": str(e)},
        )
        return []
