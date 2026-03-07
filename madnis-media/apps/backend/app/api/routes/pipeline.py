import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId
from app.api.routes.access import ensure_project_access
from app.db import (
    ActivityLogRepository,
    AssetRepository,
    ProjectRepository,
    ShotRepository,
    get_activity_log_repository,
    get_asset_repository,
    get_project_repository,
    get_shot_repository,
)
from app.pipeline.orchestrator import (
    get_pipeline_prompts,
    get_pipeline_status,
    handle_pipeline_checkpoint,
    pause_pipeline_for_project,
    regenerate_pipeline_prompt,
    resume_pipeline_for_project,
    start_pipeline_for_project,
    update_pipeline_prompt,
)
from app.pipeline.phases import Phase, PipelineStatus

router = APIRouter()
logger = logging.getLogger(__name__)


PIPELINE_PHASES = (
    "ideation",
    "script_generation",
    "asset_generation",
    "shot_prompt_building",
    "frame_generation",
    "video_generation",
    "audio_production",
    "assembly_export",
)


class PipelineStatusResponse(BaseModel):
    project_id: UUID
    status: str
    current_phase: str
    progress: float
    phases: dict[str, dict[str, Any]]
    error_message: str | None = None
    checkpoint_required: str | None = None
    checkpoint_data: dict[str, Any] | None = None


class CheckpointApproveRequest(BaseModel):
    notes: str | None = None


class CheckpointEditRequest(BaseModel):
    edit_instructions: str
    specific_sections: list[str] | None = None


class RegenerateAssetsRequest(BaseModel):
    asset_ids: list[str]
    reason: str | None = None
    feedback: str | None = None


class RetryPhaseRequest(BaseModel):
    phase: str


class PromptResponse(BaseModel):
    id: str
    shot_id: str
    text: str
    negative_prompt: str | None = None
    generation_params: dict[str, Any] = Field(default_factory=dict)
    references: dict[str, Any] = Field(default_factory=dict)
    updated_at: str | None = None


class PromptListResponse(BaseModel):
    items: list[PromptResponse]
    total: int


class PromptUpdateRequest(BaseModel):
    text: str | None = None
    negative_prompt: str | None = None
    generation_params: dict[str, Any] = Field(default_factory=dict)
    references: dict[str, Any] = Field(default_factory=dict)


class PromptRegenerateRequest(BaseModel):
    feedback: str | None = None


class DashboardResponse(BaseModel):
    project_id: UUID
    current_phase: str
    overall_progress: float
    pending_approvals: int
    completed_assets: int
    total_assets: int
    shots_completed: int
    shots_total: int
    estimated_completion: datetime | None = None
    recent_activity: list[dict[str, Any]]


class MessageResponse(BaseModel):
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


def _to_prompt_response(prompt: dict[str, Any]) -> PromptResponse:
    shot_id = str(prompt.get("shot_id") or prompt.get("id") or "")
    negative_prompt = prompt.get("negative_prompt")
    generation_params = prompt.get("generation_params")
    references = prompt.get("asset_references")
    updated_at = prompt.get("updated_at")

    return PromptResponse(
        id=shot_id,
        shot_id=shot_id,
        text=str(prompt.get("prompt") or ""),
        negative_prompt=(str(negative_prompt) if negative_prompt else None),
        generation_params=(generation_params if isinstance(generation_params, dict) else {}),
        references=(references if isinstance(references, dict) else {}),
        updated_at=(str(updated_at) if updated_at else None),
    )


async def _check_project_access(
    project_id: UUID,
    user_id: UUID,
    project_repo: ProjectRepository,
) -> dict:
    logger.debug(
        "Validating pipeline project access",
        extra={"project_id": str(project_id), "user_id": str(user_id)},
    )
    return await ensure_project_access(project_id, user_id, project_repo=project_repo)


def _phase_name(phase: Phase | int | str) -> str:
    if isinstance(phase, Phase):
        return phase.name.lower()
    if isinstance(phase, int):
        try:
            return Phase(phase).name.lower()
        except Exception:
            return "ideation"
    return str(phase).lower()


def _phase_map(status_obj: PipelineStatus) -> dict[str, dict[str, Any]]:
    current_phase_name = _phase_name(status_obj.current_phase)
    current_index = (
        PIPELINE_PHASES.index(current_phase_name) if current_phase_name in PIPELINE_PHASES else 0
    )

    phases: dict[str, dict[str, Any]] = {}
    for idx, phase in enumerate(PIPELINE_PHASES):
        state = "pending"
        progress = 0.0
        phase_window = status_obj.phase_timestamps.get(phase, {})

        if idx < current_index:
            state = "completed"
            progress = 1.0
        elif idx == current_index:
            state = (
                "running" if status_obj.status in {"running", "checkpoint"} else status_obj.status
            )
            progress = float(status_obj.phase_progress)

        if status_obj.status in {"failed", "cancelled", "paused"} and idx == current_index:
            state = status_obj.status

        if phase_window.get("completed_at"):
            state = "completed"
            progress = 1.0
        elif phase_window.get("started_at") and phase == current_phase_name and progress <= 0:
            progress = 0.01

        phases[phase] = {"status": state, "progress": progress, "error": status_obj.error}

    return phases


def _status_payload(project_id: UUID, status_obj: PipelineStatus | None) -> dict[str, Any]:
    if status_obj is None:
        phases = {
            phase: {"status": "pending", "progress": 0.0, "error": None}
            for phase in PIPELINE_PHASES
        }
        return {
            "project_id": project_id,
            "status": "pending",
            "current_phase": "idle",
            "progress": 0.0,
            "phases": phases,
            "error_message": None,
            "checkpoint_required": None,
            "checkpoint_data": None,
        }

    current_phase = _phase_name(status_obj.current_phase)
    checkpoint_required = current_phase if status_obj.status == "checkpoint" else None

    return {
        "project_id": project_id,
        "status": status_obj.status,
        "current_phase": current_phase,
        "progress": float(status_obj.overall_progress),
        "phases": _phase_map(status_obj),
        "error_message": status_obj.error,
        "checkpoint_required": checkpoint_required,
        "checkpoint_data": status_obj.checkpoint_data if checkpoint_required else None,
    }


@router.post("/projects/{project_id}/pipeline/start", response_model=MessageResponse)
async def start_pipeline(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Starting pipeline",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    await start_pipeline_for_project(project_id, initial_idea="")
    pipeline_status = await get_pipeline_status(project_id)
    logger.info(
        "Pipeline start submitted",
        extra={
            "project_id": str(project_id),
            "phase": _phase_name(pipeline_status.current_phase) if pipeline_status else "ideation",
        },
    )

    return MessageResponse(
        message="Pipeline started successfully",
        data={
            "phase": _phase_name(pipeline_status.current_phase) if pipeline_status else "ideation",
            "status": "running",
            "pipeline": _status_payload(project_id, pipeline_status),
        },
    )


@router.post("/projects/{project_id}/pipeline/resume", response_model=MessageResponse)
async def resume_pipeline(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Resuming pipeline",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    await resume_pipeline_for_project(project_id)
    pipeline_status = await get_pipeline_status(project_id)
    current_phase = _phase_name(pipeline_status.current_phase) if pipeline_status else "ideation"
    logger.info("Pipeline resumed", extra={"project_id": str(project_id), "phase": current_phase})

    return MessageResponse(
        message="Pipeline resumed",
        data={
            "phase": current_phase,
            "status": "running",
            "pipeline": _status_payload(project_id, pipeline_status),
        },
    )


@router.post("/projects/{project_id}/pipeline/pause", response_model=MessageResponse)
async def pause_pipeline(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Pausing pipeline",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    await pause_pipeline_for_project(project_id)
    pipeline_status = await get_pipeline_status(project_id)
    current_phase = _phase_name(pipeline_status.current_phase) if pipeline_status else "ideation"
    logger.info("Pipeline paused", extra={"project_id": str(project_id), "phase": current_phase})

    return MessageResponse(
        message="Pipeline paused",
        data={
            "phase": current_phase,
            "status": "paused",
            "pipeline": _status_payload(project_id, pipeline_status),
        },
    )


@router.get("/projects/{project_id}/pipeline/status", response_model=PipelineStatusResponse)
async def get_pipeline_status_route(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> PipelineStatusResponse:
    logger.info(
        "Fetching pipeline status",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)
    payload = _status_payload(project_id, await get_pipeline_status(project_id))
    logger.debug(
        "Pipeline status payload generated",
        extra={"project_id": str(project_id), "status": payload.get("status")},
    )
    return PipelineStatusResponse(**payload)


@router.get("/projects/{project_id}/pipeline", response_model=PipelineStatusResponse)
async def get_pipeline_status_alias(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> PipelineStatusResponse:
    logger.debug("Pipeline status alias invoked", extra={"project_id": str(project_id)})
    return await get_pipeline_status_route(project_id, current_user_id, project_repo=project_repo)


@router.post("/projects/{project_id}/pipeline/retry/{phase}", response_model=MessageResponse)
async def retry_phase(
    project_id: UUID,
    phase: str,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Retrying pipeline phase",
        extra={"project_id": str(project_id), "phase": phase, "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    if phase not in PIPELINE_PHASES:
        logger.warning("Invalid pipeline phase for retry", extra={"phase": phase})
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid phase: {phase}"
        )

    await resume_pipeline_for_project(project_id)
    pipeline_status = await get_pipeline_status(project_id)
    logger.info("Pipeline retry submitted", extra={"project_id": str(project_id), "phase": phase})

    return MessageResponse(
        message=f"Retrying phase: {phase}",
        data={
            "phase": phase,
            "status": "running",
            "pipeline": _status_payload(project_id, pipeline_status),
        },
    )


@router.post("/projects/{project_id}/pipeline/retry", response_model=MessageResponse)
async def retry_phase_with_body(
    project_id: UUID,
    request: RetryPhaseRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.debug(
        "Retry phase body endpoint invoked",
        extra={"project_id": str(project_id), "phase": request.phase},
    )
    return await retry_phase(project_id, request.phase, current_user_id, project_repo=project_repo)


@router.get("/projects/{project_id}/prompts", response_model=PromptListResponse)
async def list_project_prompts(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> PromptListResponse:
    logger.info(
        "Listing project prompts",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)
    prompts = await get_pipeline_prompts(project_id)
    prompt_items = [_to_prompt_response(prompt) for prompt in prompts if isinstance(prompt, dict)]
    logger.info(
        "Project prompts listed", extra={"project_id": str(project_id), "count": len(prompt_items)}
    )
    return PromptListResponse(items=prompt_items, total=len(prompt_items))


@router.patch("/projects/{project_id}/prompts/{prompt_id}", response_model=PromptResponse)
async def patch_project_prompt(
    project_id: UUID,
    prompt_id: str,
    request: PromptUpdateRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> PromptResponse:
    logger.info(
        "Updating project prompt",
        extra={
            "project_id": str(project_id),
            "prompt_id": prompt_id,
            "user_id": str(current_user_id),
        },
    )
    await _check_project_access(project_id, current_user_id, project_repo)
    updated = await update_pipeline_prompt(
        project_id,
        prompt_id,
        {
            "text": request.text,
            "negative_prompt": request.negative_prompt,
            "generation_params": request.generation_params,
            "references": request.references,
        },
    )
    if updated is None:
        logger.warning(
            "Prompt not found for update",
            extra={"project_id": str(project_id), "prompt_id": prompt_id},
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")
    logger.info(
        "Project prompt updated", extra={"project_id": str(project_id), "prompt_id": prompt_id}
    )
    return _to_prompt_response(updated)


@router.post(
    "/projects/{project_id}/prompts/{prompt_id}/regenerate",
    response_model=MessageResponse,
)
async def regenerate_project_prompt(
    project_id: UUID,
    prompt_id: str,
    request: PromptRegenerateRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Regenerating project prompt",
        extra={
            "project_id": str(project_id),
            "prompt_id": prompt_id,
            "user_id": str(current_user_id),
        },
    )
    await _check_project_access(project_id, current_user_id, project_repo)
    updated = await regenerate_pipeline_prompt(project_id, prompt_id, request.feedback)
    if updated is None:
        logger.warning(
            "Prompt not found for regeneration",
            extra={"project_id": str(project_id), "prompt_id": prompt_id},
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")
    logger.info(
        "Prompt marked for regeneration",
        extra={"project_id": str(project_id), "prompt_id": prompt_id},
    )
    return MessageResponse(
        message="Prompt marked for regeneration",
        data={
            "prompt_id": prompt_id,
            "feedback": request.feedback,
            "prompt": _to_prompt_response(updated).model_dump(),
        },
    )


@router.post("/projects/{project_id}/checkpoints/brief/approve", response_model=MessageResponse)
async def approve_brief(
    project_id: UUID,
    request: CheckpointApproveRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Approving pipeline brief",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    await handle_pipeline_checkpoint(project_id, "approve", {"notes": request.notes})
    pipeline_status = await get_pipeline_status(project_id)
    logger.info("Pipeline brief approved", extra={"project_id": str(project_id)})

    return MessageResponse(
        message="Brief approved",
        data={
            "approved": True,
            "notes": request.notes,
            "pipeline": _status_payload(project_id, pipeline_status),
        },
    )


@router.post("/projects/{project_id}/pipeline/brief/approve", response_model=MessageResponse)
async def approve_brief_alias(
    project_id: UUID,
    request: CheckpointApproveRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.debug("Approve brief alias invoked", extra={"project_id": str(project_id)})
    return await approve_brief(project_id, request, current_user_id, project_repo=project_repo)


@router.post("/projects/{project_id}/checkpoints/brief/edit", response_model=MessageResponse)
async def request_brief_edits(
    project_id: UUID,
    request: CheckpointEditRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Requesting brief edits",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    await handle_pipeline_checkpoint(
        project_id,
        "respond",
        {
            "edit_instructions": request.edit_instructions,
            "specific_sections": request.specific_sections,
        },
    )
    pipeline_status = await get_pipeline_status(project_id)
    logger.info("Brief edit request submitted", extra={"project_id": str(project_id)})

    return MessageResponse(
        message="Brief edit request submitted",
        data={
            "edit_instructions": request.edit_instructions,
            "specific_sections": request.specific_sections,
            "pipeline": _status_payload(project_id, pipeline_status),
        },
    )


@router.patch("/projects/{project_id}/pipeline/brief", response_model=MessageResponse)
async def request_brief_edits_alias(
    project_id: UUID,
    request: CheckpointEditRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.debug("Request brief edits alias invoked", extra={"project_id": str(project_id)})
    return await request_brief_edits(
        project_id, request, current_user_id, project_repo=project_repo
    )


@router.post("/projects/{project_id}/checkpoints/assets/approve", response_model=MessageResponse)
async def approve_assets(
    project_id: UUID,
    request: CheckpointApproveRequest,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Approving pipeline assets",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    approved_asset_ids: list[str] = []
    for asset in await asset_repo.get_by_project(project_id):
        if asset.get("status") not in {"pending", "pending_approval", "generating", "running"}:
            continue

        try:
            asset_id = UUID(str(asset["id"]))
        except Exception:
            logger.debug(
                "Skipping asset with invalid UUID during approve",
                extra={"project_id": str(project_id)},
            )
            continue

        await asset_repo.approve(asset_id)
        approved_asset_ids.append(str(asset_id))

    await handle_pipeline_checkpoint(project_id, "approve", {"notes": request.notes})
    pipeline_status = await get_pipeline_status(project_id)
    logger.info(
        "Pipeline assets approved",
        extra={"project_id": str(project_id), "approved_asset_count": len(approved_asset_ids)},
    )

    return MessageResponse(
        message="Assets approved",
        data={
            "approved": True,
            "notes": request.notes,
            "approved_asset_ids": approved_asset_ids,
            "pipeline": _status_payload(project_id, pipeline_status),
        },
    )


@router.post("/projects/{project_id}/pipeline/assets/approve", response_model=MessageResponse)
async def approve_assets_alias(
    project_id: UUID,
    request: CheckpointApproveRequest,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.debug("Approve assets alias invoked", extra={"project_id": str(project_id)})
    return await approve_assets(
        project_id,
        request,
        current_user_id,
        asset_repo=asset_repo,
        project_repo=project_repo,
    )


@router.post("/projects/{project_id}/checkpoints/assets/regenerate", response_model=MessageResponse)
async def regenerate_assets(
    project_id: UUID,
    request: RegenerateAssetsRequest,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.info(
        "Regenerating selected assets",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    updated_asset_ids: list[str] = []
    for asset_id_raw in request.asset_ids:
        try:
            asset_id = UUID(asset_id_raw)
        except Exception:
            logger.warning(
                "Skipping invalid asset id during regeneration", extra={"asset_id": asset_id_raw}
            )
            continue

        await asset_repo.update_asset(asset_id, {"status": "regenerating"})
        updated_asset_ids.append(str(asset_id))

    await handle_pipeline_checkpoint(
        project_id,
        "reject",
        {
            "asset_ids": request.asset_ids,
            "reason": request.reason or request.feedback,
        },
    )
    pipeline_status = await get_pipeline_status(project_id)
    logger.info(
        "Asset regeneration request submitted",
        extra={"project_id": str(project_id), "asset_count": len(updated_asset_ids)},
    )

    return MessageResponse(
        message="Asset regeneration requested",
        data={
            "asset_ids": updated_asset_ids,
            "reason": request.reason or request.feedback,
            "pipeline": _status_payload(project_id, pipeline_status),
        },
    )


@router.post("/projects/{project_id}/pipeline/assets/regenerate", response_model=MessageResponse)
async def regenerate_assets_alias(
    project_id: UUID,
    request: RegenerateAssetsRequest,
    current_user_id: CurrentUserId,
    asset_repo: AssetRepository = Depends(get_asset_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    logger.debug("Regenerate assets alias invoked", extra={"project_id": str(project_id)})
    return await regenerate_assets(
        project_id,
        request,
        current_user_id,
        asset_repo=asset_repo,
        project_repo=project_repo,
    )


@router.get("/projects/{project_id}/dashboard", response_model=DashboardResponse)
async def get_dashboard(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    asset_repo: AssetRepository = Depends(get_asset_repository),
    shot_repo: ShotRepository = Depends(get_shot_repository),
    activity_repo: ActivityLogRepository = Depends(get_activity_log_repository),
) -> DashboardResponse:
    logger.info(
        "Fetching pipeline dashboard",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    pipeline_status = await get_pipeline_status(project_id)
    payload = _status_payload(project_id, pipeline_status)

    assets = await asset_repo.get_by_project(project_id)
    shots = await shot_repo.get_by_project(project_id)
    activity = await activity_repo.get_recent(project_id, limit=20)

    completed_assets = sum(
        1 for asset in assets if asset.get("status") in {"complete", "completed", "approved"}
    )
    shots_completed = sum(1 for shot in shots if shot.get("status") in {"complete", "completed"})

    estimated_completion = None
    if pipeline_status and pipeline_status.status in {"running", "checkpoint", "paused"}:
        remaining_seconds = int(getattr(pipeline_status, "last_time_estimate_seconds", 0) or 0)
        if remaining_seconds > 0:
            estimated_completion = datetime.now(UTC) + timedelta(seconds=remaining_seconds)

    logger.info(
        "Pipeline dashboard computed",
        extra={
            "project_id": str(project_id),
            "assets_total": len(assets),
            "shots_total": len(shots),
        },
    )
    return DashboardResponse(
        project_id=project_id,
        current_phase=payload["current_phase"],
        overall_progress=float(payload["progress"]),
        pending_approvals=1 if payload["checkpoint_required"] else 0,
        completed_assets=completed_assets,
        total_assets=len(assets),
        shots_completed=shots_completed,
        shots_total=len(shots),
        estimated_completion=estimated_completion,
        recent_activity=activity,
    )
