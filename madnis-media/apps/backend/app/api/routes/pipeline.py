import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId
from app.api.routes.access import ensure_project_access
from app.core.exceptions import PermissionDeniedError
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
from app.modules.pipeline import ProjectDetailsService, get_project_details_service
from app.pipeline.orchestrator import (
    continue_pipeline_stage,
    extend_pipeline_scope,
    get_pipeline_orchestrator,
    get_pipeline_prompts,
    get_pipeline_status,
    handle_pipeline_checkpoint,
    pause_pipeline_for_project,
    regenerate_pipeline_prompt,
    resume_pipeline_for_project,
    start_pipeline_for_project,
    update_pipeline_prompt,
)
from app.pipeline.phases import Phase, PipelineStage, PipelineStatus
from app.pipeline.readiness import (
    PipelineReadinessReport,
    evaluate_pipeline_readiness,
    resolve_pipeline_scope,
)
from app.services.billing_service import BillingService, get_billing_service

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


def _get_project_details_service(
    project_repo: ProjectRepository = Depends(get_project_repository),
    asset_repo: AssetRepository = Depends(get_asset_repository),
    shot_repo: ShotRepository = Depends(get_shot_repository),
) -> ProjectDetailsService:
    return get_project_details_service(
        project_repo=project_repo,
        asset_repo=asset_repo,
        shot_repo=shot_repo,
    )


class PipelineStatusResponse(BaseModel):
    project_id: UUID
    run_id: str | None = None
    status: str
    current_phase: str
    progress: float
    phases: dict[str, dict[str, Any]]
    error_message: str | None = None
    checkpoint_required: str | None = None
    live_generations: list[dict[str, Any]] = Field(default_factory=list)
    current_stage: str | None = None
    completed_stages: list[str] = Field(default_factory=list)
    scope: dict[str, Any] = Field(default_factory=dict)
    status_revision: int = 0
    last_persisted_at: str | None = None
    persistence_mode: str = "unknown"
    degraded_reasons: list[str] = Field(default_factory=list)
    last_error_code: str | None = None
    last_error_stage: str | None = None


class CheckpointApproveRequest(BaseModel):
    notes: str | None = None
    asset_ids: list[str] | None = None


class CheckpointEditRequest(BaseModel):
    edit_instructions: str
    specific_sections: list[str] | None = None


class ExtendScopeRequest(BaseModel):
    target_stage: str = Field(
        ...,
        description="New target stage to extend pipeline scope to",
        pattern=r"^(scripts|prompts|images|videos|audio|assembly)$",
    )


class ContinueStageRequest(BaseModel):
    """Empty body - just signals the user wants to continue."""

    pass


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
    prompt_type: str | None = None
    phase: str | None = None
    entity_id: str | None = None
    entity_type: str | None = None
    editable: bool = True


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
    prompt_id = str(prompt.get("id") or prompt.get("shot_id") or "")
    shot_id = str(prompt.get("shot_id") or prompt.get("entity_id") or prompt_id or "")
    negative_prompt = prompt.get("negative_prompt")
    generation_params = prompt.get("generation_params")
    references = prompt.get("asset_references")
    updated_at = prompt.get("updated_at")
    prompt_type = prompt.get("prompt_type")
    phase = prompt.get("phase")
    entity_id = prompt.get("entity_id")
    entity_type = prompt.get("entity_type")
    editable = prompt.get("editable")

    return PromptResponse(
        id=prompt_id,
        shot_id=shot_id,
        text=str(prompt.get("prompt") or ""),
        negative_prompt=(str(negative_prompt) if negative_prompt else None),
        generation_params=(generation_params if isinstance(generation_params, dict) else {}),
        references=(references if isinstance(references, dict) else {}),
        updated_at=(str(updated_at) if updated_at else None),
        prompt_type=(str(prompt_type) if prompt_type else None),
        phase=(str(phase) if phase else None),
        entity_id=(str(entity_id) if entity_id else None),
        entity_type=(str(entity_type) if entity_type else None),
        editable=bool(True if editable is None else editable),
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


def _pipeline_scope_preferences(
    project: dict[str, Any],
) -> tuple[PipelineStage, bool, bool, bool]:
    preferences = project.get("user_preferences") if isinstance(project, dict) else None
    return resolve_pipeline_scope(preferences if isinstance(preferences, dict) else None)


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
            state = status_obj.status
            progress = float(status_obj.phase_progress)

        if status_obj.status in {"failed", "cancelled", "paused"} and idx == current_index:
            state = status_obj.status

        if phase_window.get("completed_at"):
            state = "completed"
            progress = 1.0
        elif phase_window.get("started_at") and phase == current_phase_name and progress <= 0:
            progress = 0.01

        phases[phase] = {
            "status": state,
            "progress": progress,
            "error": status_obj.error_message or status_obj.error,
        }

    return phases


def _live_generations_payload(context: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(context, dict):
        return []
    live_generations = context.get("live_generations")
    if not isinstance(live_generations, list):
        return []
    items = [item for item in live_generations if isinstance(item, dict)]
    items.sort(
        key=lambda item: str(item.get("updated_at") or item.get("started_at") or ""),
        reverse=True,
    )
    return items


def _status_payload(
    project_id: UUID,
    status_obj: PipelineStatus | None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if status_obj is None:
        phases = {
            phase: {"status": "pending", "progress": 0.0, "error": None}
            for phase in PIPELINE_PHASES
        }
        return {
            "project_id": project_id,
            "run_id": None,
            "status": "pending",
            "current_phase": "idle",
            "progress": 0.0,
            "phases": phases,
            "error_message": None,
            "checkpoint_required": None,
            "live_generations": _live_generations_payload(context),
            "current_stage": "scripts",
            "completed_stages": [],
            "scope": {},
            "status_revision": 0,
            "last_persisted_at": None,
            "persistence_mode": "unknown",
            "degraded_reasons": [],
            "last_error_code": None,
            "last_error_stage": None,
        }

    current_phase = _phase_name(status_obj.current_phase)
    checkpoint_required = current_phase if status_obj.status == "checkpoint" else None

    return {
        "project_id": project_id,
        "run_id": status_obj.run_id,
        "status": status_obj.status,
        "current_phase": current_phase,
        "progress": float(status_obj.overall_progress),
        "phases": _phase_map(status_obj),
        "error_message": status_obj.error_message or status_obj.error,
        "checkpoint_required": checkpoint_required,
        "live_generations": _live_generations_payload(context),
        "current_stage": status_obj.current_stage.value if status_obj.current_stage else "scripts",
        "completed_stages": [s.value for s in status_obj.completed_stages],
        "scope": status_obj.scope.model_dump() if status_obj.scope else {},
        "status_revision": status_obj.status_revision,
        "last_persisted_at": status_obj.last_persisted_at,
        "persistence_mode": status_obj.persistence_mode,
        "degraded_reasons": list(status_obj.degraded_reasons),
        "last_error_code": status_obj.last_error_code,
        "last_error_stage": status_obj.last_error_stage,
    }


@router.post("/projects/{project_id}/pipeline/start", response_model=MessageResponse)
async def start_pipeline(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    billing_service: BillingService = Depends(get_billing_service),
) -> MessageResponse:
    logger.info(
        "Starting pipeline",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    project = await _check_project_access(project_id, current_user_id, project_repo)

    subscription = await billing_service.get_current_subscription(current_user_id)
    if not subscription:
        raise PermissionDeniedError(
            message="Active subscription required to start pipeline",
            resource_type="subscription",
        )

    target_stage, skip_audio, qc_required, require_approval = _pipeline_scope_preferences(project)
    readiness = evaluate_pipeline_readiness(
        project_id=project_id,
        target_stage=target_stage,
        skip_audio=skip_audio,
        qc_required=qc_required,
        require_approval=require_approval,
    )
    if not readiness.ready:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "PIPELINE_NOT_READY",
                "message": "Pipeline prerequisites are not satisfied for the requested scope",
                "details": readiness.model_dump(mode="json"),
            },
        )

    idea_document = project.get("idea_document")
    initial_idea = ""
    if isinstance(idea_document, dict):
        initial_idea = str(
            idea_document.get("raw_idea") or idea_document.get("creative_summary") or ""
        ).strip()
    if not initial_idea:
        initial_idea = str(project.get("description") or "").strip()
    if not initial_idea:
        # row_mappers.map_project_row() already normalises title -> name
        initial_idea = str(project.get("name") or "").strip()

    start_context = {"initial_idea": initial_idea} if initial_idea else {}
    # Pass user_preferences so the orchestrator doesn't need a separate repo call
    user_preferences = project.get("user_preferences")
    if isinstance(user_preferences, dict):
        start_context["user_preferences"] = {
            **user_preferences,
            "target_stage": target_stage.value,
            "skip_audio": skip_audio,
            "qc_required": qc_required,
            "require_approval": require_approval,
        }
    try:
        await start_pipeline_for_project(
            project_id,
            initial_idea=initial_idea,
            context=start_context or None,
        )
    except RuntimeError as exc:
        if "SUPABASE_SERVICE_KEY" not in str(exc):
            raise
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "PIPELINE_PERSISTENCE_UNAVAILABLE",
                "message": str(exc),
            },
        ) from exc
    pipeline_status = await get_pipeline_status(project_id)
    pipeline_context = await get_pipeline_orchestrator().get_context(project_id)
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
            "pipeline": _status_payload(project_id, pipeline_status, pipeline_context),
        },
    )


@router.get("/projects/{project_id}/pipeline/readiness", response_model=PipelineReadinessReport)
async def get_pipeline_readiness(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> PipelineReadinessReport:
    project = await _check_project_access(project_id, current_user_id, project_repo)
    target_stage, skip_audio, qc_required, require_approval = _pipeline_scope_preferences(project)
    return evaluate_pipeline_readiness(
        project_id=project_id,
        target_stage=target_stage,
        skip_audio=skip_audio,
        qc_required=qc_required,
        require_approval=require_approval,
    )


@router.post("/projects/{project_id}/pipeline/resume", response_model=MessageResponse)
async def resume_pipeline(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    billing_service: BillingService = Depends(get_billing_service),
) -> MessageResponse:
    logger.info(
        "Resuming pipeline",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    subscription = await billing_service.get_current_subscription(current_user_id)
    if not subscription:
        raise PermissionDeniedError(
            message="Active subscription required to resume pipeline",
            resource_type="subscription",
        )

    try:
        await resume_pipeline_for_project(project_id)
    except RuntimeError as exc:
        if "SUPABASE_SERVICE_KEY" not in str(exc):
            raise
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "PIPELINE_PERSISTENCE_UNAVAILABLE",
                "message": str(exc),
            },
        ) from exc
    pipeline_status = await get_pipeline_status(project_id)
    pipeline_context = await get_pipeline_orchestrator().get_context(project_id)
    current_phase = _phase_name(pipeline_status.current_phase) if pipeline_status else "ideation"
    logger.info("Pipeline resumed", extra={"project_id": str(project_id), "phase": current_phase})

    return MessageResponse(
        message="Pipeline resumed",
        data={
            "phase": current_phase,
            "status": "running",
            "pipeline": _status_payload(project_id, pipeline_status, pipeline_context),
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
    pipeline_context = await get_pipeline_orchestrator().get_context(project_id)
    current_phase = _phase_name(pipeline_status.current_phase) if pipeline_status else "ideation"
    logger.info("Pipeline paused", extra={"project_id": str(project_id), "phase": current_phase})

    return MessageResponse(
        message="Pipeline paused",
        data={
            "phase": current_phase,
            "status": "paused",
            "pipeline": _status_payload(project_id, pipeline_status, pipeline_context),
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
    context = await get_pipeline_orchestrator().get_context(project_id)
    status_obj = await get_pipeline_status(project_id)
    if status_obj is None:
        project = await project_repo.get_by_id(project_id)
        raw_status = project.get("pipeline_status") if project else None
        status_obj = PipelineStatus(**raw_status) if isinstance(raw_status, dict) else None
    payload = _status_payload(project_id, status_obj, context)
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
    billing_service: BillingService = Depends(get_billing_service),
) -> MessageResponse:
    logger.info(
        "Retrying pipeline phase",
        extra={"project_id": str(project_id), "phase": phase, "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    subscription = await billing_service.get_current_subscription(current_user_id)
    if not subscription:
        raise PermissionDeniedError(
            message="Active subscription required to retry pipeline phases",
            resource_type="subscription",
        )

    if phase not in PIPELINE_PHASES:
        logger.warning("Invalid pipeline phase for retry", extra={"phase": phase})
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid phase: {phase}"
        )

    await resume_pipeline_for_project(project_id)
    pipeline_status = await get_pipeline_status(project_id)
    pipeline_context = await get_pipeline_orchestrator().get_context(project_id)
    logger.info("Pipeline retry submitted", extra={"project_id": str(project_id), "phase": phase})

    return MessageResponse(
        message=f"Retrying phase: {phase}",
        data={
            "phase": phase,
            "status": "running",
            "pipeline": _status_payload(project_id, pipeline_status, pipeline_context),
        },
    )


@router.post("/projects/{project_id}/pipeline/retry", response_model=MessageResponse)
async def retry_phase_with_body(
    project_id: UUID,
    request: RetryPhaseRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    billing_service: BillingService = Depends(get_billing_service),
) -> MessageResponse:
    logger.debug(
        "Retry phase body endpoint invoked",
        extra={"project_id": str(project_id), "phase": request.phase},
    )
    return await retry_phase(
        project_id, request.phase, current_user_id, project_repo=project_repo, billing_service=billing_service
    )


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

    requested_asset_ids = {asset_id for asset_id in (request.asset_ids or []) if asset_id}
    eligible_statuses = {"pending", "pending_approval", "generating", "running", "regenerating"}

    # Fetch all project assets and build lookup
    project_assets = await asset_repo.get_by_project(project_id)
    project_asset_ids = {str(asset.get("id")) for asset in project_assets if asset.get("id")}

    # Validate that all requested asset_ids belong to the project
    if requested_asset_ids:
        invalid_ids = requested_asset_ids - project_asset_ids
        if invalid_ids:
            logger.warning(
                "Requested asset_ids not found in project",
                extra={"project_id": str(project_id), "invalid_ids": list(invalid_ids)},
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Asset IDs not found in project: {', '.join(invalid_ids)}",
            )

    approved_asset_ids: list[str] = []
    pending_asset_ids: list[str] = []

    for asset in project_assets:
        status_value = str(asset.get("status") or "").strip()
        asset_id_str = str(asset.get("id") or "")
        if not asset_id_str:
            continue
        if status_value in eligible_statuses:
            pending_asset_ids.append(asset_id_str)

        if status_value not in eligible_statuses:
            continue
        if requested_asset_ids and asset_id_str not in requested_asset_ids:
            continue

        try:
            await asset_repo.approve(UUID(asset_id_str))
            approved_asset_ids.append(asset_id_str)
        except Exception:
            logger.debug(
                "Skipping asset with invalid UUID during approve",
                extra={"project_id": str(project_id), "asset_id": asset_id_str},
            )

    # Only resume the pipeline when this request fully clears pending approvals.
    should_resume_pipeline = not requested_asset_ids or (
        set(approved_asset_ids) >= set(pending_asset_ids)
    )
    if should_resume_pipeline:
        await handle_pipeline_checkpoint(
            project_id,
            "approve",
            {"notes": request.notes, "asset_ids": approved_asset_ids},
        )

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
            "checkpoint_resolved": should_resume_pipeline,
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

        asset_record = await asset_repo.get_by_id(asset_id)
        if asset_record is None:
            logger.warning(
                "Skipping missing asset during regeneration",
                extra={"project_id": str(project_id), "asset_id": str(asset_id)},
            )
            continue
        if str(asset_record.get("project_id")) != str(project_id):
            logger.warning(
                "Skipping cross-project asset during regeneration",
                extra={
                    "project_id": str(project_id),
                    "asset_id": str(asset_id),
                    "asset_project_id": str(asset_record.get("project_id")),
                },
            )
            continue

        await asset_repo.update_asset(asset_id, {"status": "regenerating"})
        updated_asset_ids.append(str(asset_id))

    if not updated_asset_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching assets found for this project",
        )

    await handle_pipeline_checkpoint(
        project_id,
        "reject",
        {
            "asset_ids": updated_asset_ids,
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


@router.post(
    "/projects/{project_id}/pipeline/extend-scope",
    response_model=MessageResponse,
)
async def extend_scope(
    project_id: UUID,
    request: ExtendScopeRequest,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    """Extend the pipeline's target scope to a later stage."""
    logger.info(
        "Pipeline scope extension requested",
        extra={"project_id": str(project_id), "target_stage": request.target_stage},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    try:
        # Validate the stage value
        PipelineStage(request.target_stage)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid stage: {request.target_stage}",
        )

    try:
        await extend_pipeline_scope(project_id, request.target_stage)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    pipeline_status = await get_pipeline_status(project_id)
    pipeline_context = await get_pipeline_orchestrator().get_context(project_id)

    return MessageResponse(
        message=f"Pipeline scope extended to '{request.target_stage}'",
        data={
            "target_stage": request.target_stage,
            "pipeline": _status_payload(project_id, pipeline_status, pipeline_context),
        },
    )


@router.post(
    "/projects/{project_id}/pipeline/continue-stage",
    response_model=MessageResponse,
)
async def continue_stage(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> MessageResponse:
    """Continue pipeline to the next stage after user review."""
    logger.info(
        "Pipeline stage continue requested",
        extra={"project_id": str(project_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    try:
        await continue_pipeline_stage(project_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    pipeline_status = await get_pipeline_status(project_id)
    pipeline_context = await get_pipeline_orchestrator().get_context(project_id)

    return MessageResponse(
        message="Pipeline continuing to next stage",
        data={
            "pipeline": _status_payload(project_id, pipeline_status, pipeline_context),
        },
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


# ============================================================================
# PROJECT DETAILS ENDPOINTS
# ============================================================================


class ReferenceImageResponse(BaseModel):
    id: str
    url: str
    thumbnail: str
    type: str
    name: str
    weight: float = 1.0


class QCResultResponse(BaseModel):
    score: int
    passed: bool
    issues: list[str]
    suggestions: list[str]


class GenerationAttemptResponse(BaseModel):
    id: str
    attempt_number: int
    status: str
    prompt_text: str | None = None
    negative_prompt: str | None = None
    full_prompt: str | None = None
    generation_params: dict[str, Any] = Field(default_factory=dict)
    provider: str | None = None
    model: str | None = None
    seed: int | None = None
    inference_time_ms: int | None = None
    error_message: str | None = None
    qc_score: int | None = None
    qc_issues: list[str] = Field(default_factory=list)
    qc_suggestions: list[str] = Field(default_factory=list)
    created_at: str | None = None


class AssetDetailsResponse(BaseModel):
    id: str
    type: str
    name: str
    status: str
    thumbnail: str | None = None
    file_url: str | None = None
    prompt: dict[str, str] = Field(default_factory=dict)
    generation_params: dict[str, Any] = Field(default_factory=dict)
    references: list[ReferenceImageResponse] = Field(default_factory=list)
    qc_result: QCResultResponse | None = None
    generation_history: list[GenerationAttemptResponse] = Field(default_factory=list)
    created_at: str | None = None
    updated_at: str | None = None
    inference_time_ms: int | None = None
    shot_id: str | None = None
    character_id: str | None = None
    location_id: str | None = None


class DialogueLineResponse(BaseModel):
    character_id: str
    character_name: str
    line: str
    emotion: str | None = None
    delivery_note: str | None = None


class ShotDetailsResponse(BaseModel):
    id: str
    number: int
    status: str
    duration: float
    shot_type: str
    camera_movement: str | None = None
    action_description: str | None = None
    emotional_beat: str | None = None
    dialogue: list[DialogueLineResponse] = Field(default_factory=list)
    characters_present: list[str] = Field(default_factory=list)
    location_id: str | None = None
    continuity_notes: list[str] = Field(default_factory=list)
    prompt: dict[str, Any] = Field(default_factory=dict)
    frame_asset: AssetDetailsResponse | None = None
    video_asset: AssetDetailsResponse | None = None
    audio_assets: list[AssetDetailsResponse] = Field(default_factory=list)
    character_refs: list[AssetDetailsResponse] = Field(default_factory=list)
    location_ref: AssetDetailsResponse | None = None
    continuity_chain: dict[str, Any] = Field(default_factory=dict)


class PhaseDetailsResponse(BaseModel):
    phase: str
    phase_number: int
    status: str
    started_at: str | None = None
    completed_at: str | None = None
    duration_seconds: float | None = None
    inputs: dict[str, Any] = Field(default_factory=dict)
    outputs: dict[str, Any] = Field(default_factory=dict)
    events: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


class GenerationStatsResponse(BaseModel):
    total_assets: int
    successful: int
    failed: int
    avg_qc_score: float
    success_rate: float


class ProjectArtifactResponse(BaseModel):
    id: str
    run_id: str | None = None
    node_id: str | None = None
    sequence: int | None = None
    phase: str
    source_type: str
    source_id: str
    artifact_kind: str
    title: str
    status: str
    created_at: str | None = None
    updated_at: str | None = None
    preview_text: str | None = None
    full_text: str | None = None
    url: str | None = None
    thumbnail_url: str | None = None
    mime_type: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    parent_artifact_id: str | None = None
    visibility: str | None = None


class LivePacketResponse(BaseModel):
    run_id: str | None = None
    current_phase: str
    overall_progress: float
    live_generations: list[dict[str, Any]] = Field(default_factory=list)
    artifacts: list[ProjectArtifactResponse] = Field(default_factory=list)


class ProjectDetailsResponse(BaseModel):
    project_id: str
    project_name: str
    idea_document: dict[str, Any] = Field(default_factory=dict)
    creative_brief: dict[str, Any] = Field(default_factory=dict)
    master_script: dict[str, Any] = Field(default_factory=dict)
    phases: list[PhaseDetailsResponse] = Field(default_factory=list)
    assets: list[AssetDetailsResponse] = Field(default_factory=list)
    shots: list[ShotDetailsResponse] = Field(default_factory=list)
    generation_stats: GenerationStatsResponse | None = None
    live_packet: LivePacketResponse


class PromptDetailsResponse(BaseModel):
    current: dict[str, Any] = Field(default_factory=dict)
    versions: list[dict[str, Any]] = Field(default_factory=list)
    generated_assets: list[dict[str, Any]] = Field(default_factory=list)


def _to_qc_result_response(qc_result) -> QCResultResponse | None:
    if not qc_result:
        return None
    return QCResultResponse(
        score=qc_result.score,
        passed=qc_result.passed,
        issues=qc_result.issues,
        suggestions=qc_result.suggestions,
    )


def _to_reference_image_response(ref) -> ReferenceImageResponse:
    return ReferenceImageResponse(
        id=ref.id,
        url=ref.url,
        thumbnail=ref.thumbnail,
        type=ref.type,
        name=ref.name,
        weight=ref.weight,
    )


def _to_generation_attempt_response(attempt) -> GenerationAttemptResponse:
    return GenerationAttemptResponse(
        id=str(attempt.id),
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        prompt_text=attempt.prompt_text,
        negative_prompt=attempt.negative_prompt,
        full_prompt=attempt.full_prompt,
        generation_params=attempt.generation_params,
        provider=attempt.provider,
        model=attempt.model,
        seed=attempt.seed,
        inference_time_ms=attempt.inference_time_ms,
        error_message=attempt.error_message,
        qc_score=attempt.qc_score,
        qc_issues=attempt.qc_issues,
        qc_suggestions=attempt.qc_suggestions,
        created_at=attempt.created_at,
    )


def _to_asset_details_response(entry: Any) -> AssetDetailsResponse:
    return AssetDetailsResponse(
        id=entry.id,
        type=entry.type,
        name=entry.name,
        status=entry.status,
        thumbnail=entry.thumbnail,
        file_url=entry.file_url,
        prompt=entry.prompt,
        generation_params=entry.generation_params,
        references=[_to_reference_image_response(r) for r in entry.references],
        qc_result=_to_qc_result_response(entry.qc_result),
        generation_history=[_to_generation_attempt_response(a) for a in entry.generation_history],
        created_at=entry.created_at,
        updated_at=entry.updated_at,
        inference_time_ms=entry.inference_time_ms,
        shot_id=entry.shot_id,
        character_id=entry.character_id,
        location_id=entry.location_id,
    )


def _to_dialogue_line_response(d) -> DialogueLineResponse:
    return DialogueLineResponse(
        character_id=d.character_id,
        character_name=d.character_name,
        line=d.line,
        emotion=d.emotion,
        delivery_note=d.delivery_note,
    )


def _to_shot_details_response(entry: Any) -> ShotDetailsResponse:
    return ShotDetailsResponse(
        id=entry.id,
        number=entry.number,
        status=entry.status,
        duration=entry.duration,
        shot_type=entry.shot_type,
        camera_movement=entry.camera_movement,
        action_description=entry.action_description,
        emotional_beat=entry.emotional_beat,
        dialogue=[_to_dialogue_line_response(d) for d in entry.dialogue],
        characters_present=entry.characters_present,
        location_id=entry.location_id,
        continuity_notes=entry.continuity_notes,
        prompt=entry.prompt,
        frame_asset=_to_asset_details_response(entry.frame_asset) if entry.frame_asset else None,
        video_asset=_to_asset_details_response(entry.video_asset) if entry.video_asset else None,
        audio_assets=[_to_asset_details_response(a) for a in entry.audio_assets],
        character_refs=[_to_asset_details_response(a) for a in entry.character_refs],
        location_ref=_to_asset_details_response(entry.location_ref) if entry.location_ref else None,
        continuity_chain=entry.continuity_chain,
    )


def _to_phase_details_response(entry: Any) -> PhaseDetailsResponse:
    return PhaseDetailsResponse(
        phase=entry.phase,
        phase_number=entry.phase_number,
        status=entry.status,
        started_at=entry.started_at,
        completed_at=entry.completed_at,
        duration_seconds=entry.duration_seconds,
        inputs=entry.inputs,
        outputs=entry.outputs,
        events=entry.events,
        error=entry.error,
    )


def _to_generation_stats_response(stats: Any) -> GenerationStatsResponse:
    return GenerationStatsResponse(
        total_assets=stats.get("total_assets", 0),
        successful=stats.get("successful", 0),
        failed=stats.get("failed", 0),
        avg_qc_score=stats.get("avg_qc_score", 0.0),
        success_rate=stats.get("success_rate", 0.0),
    )


def _to_project_artifact_response(artifact: Any) -> ProjectArtifactResponse:
    return ProjectArtifactResponse(
        id=artifact.id,
        run_id=getattr(artifact, "run_id", None),
        node_id=getattr(artifact, "node_id", None),
        sequence=getattr(artifact, "sequence", None),
        phase=artifact.phase,
        source_type=artifact.source_type,
        source_id=artifact.source_id,
        artifact_kind=artifact.artifact_kind,
        title=artifact.title,
        status=artifact.status,
        created_at=artifact.created_at,
        updated_at=artifact.updated_at,
        preview_text=artifact.preview_text,
        full_text=artifact.full_text,
        url=artifact.url,
        thumbnail_url=artifact.thumbnail_url,
        mime_type=artifact.mime_type,
        metadata=artifact.metadata,
        parent_artifact_id=artifact.parent_artifact_id,
        visibility=getattr(artifact, "visibility", None),
    )


def _to_live_packet_response(packet: Any) -> LivePacketResponse:
    return LivePacketResponse(
        run_id=getattr(packet, "run_id", None),
        current_phase=packet.current_phase,
        overall_progress=packet.overall_progress,
        live_generations=packet.live_generations,
        artifacts=[_to_project_artifact_response(artifact) for artifact in packet.artifacts],
    )


@router.get("/projects/{project_id}/details", response_model=ProjectDetailsResponse)
async def get_project_details(
    project_id: UUID,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    details_service: ProjectDetailsService = Depends(_get_project_details_service),
) -> ProjectDetailsResponse:
    """Get complete details for a project including all phases, assets, and shots."""
    logger.info(
        "Fetching project details",
        extra={"project_id": str(project_id), "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    details = await details_service.get_project_details(project_id)

    logger.info(
        "Project details fetched",
        extra={
            "project_id": str(project_id),
            "assets_count": len(details.assets),
            "shots_count": len(details.shots),
        },
    )

    return ProjectDetailsResponse(
        project_id=details.project_id,
        project_name=details.project_name,
        idea_document=details.idea_document,
        creative_brief=details.creative_brief,
        master_script=details.master_script,
        phases=[_to_phase_details_response(p) for p in details.phases],
        assets=[_to_asset_details_response(a) for a in details.assets],
        shots=[_to_shot_details_response(s) for s in details.shots],
        generation_stats=_to_generation_stats_response(details.generation_stats),
        live_packet=_to_live_packet_response(details.live_packet),
    )


@router.get("/projects/{project_id}/assets/{asset_id}/details", response_model=AssetDetailsResponse)
async def get_asset_details(
    project_id: UUID,
    asset_id: str,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    details_service: ProjectDetailsService = Depends(_get_project_details_service),
) -> AssetDetailsResponse:
    """Get detailed information for a specific asset including prompts, references, and history."""
    logger.info(
        "Fetching asset details",
        extra={
            "project_id": str(project_id),
            "asset_id": asset_id,
            "user_id": str(current_user_id),
        },
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    details = await details_service.get_asset_details(project_id, asset_id)

    if not details:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    logger.info(
        "Asset details fetched",
        extra={"project_id": str(project_id), "asset_id": asset_id},
    )

    return _to_asset_details_response(details)


@router.get("/projects/{project_id}/shots/{shot_id}/details", response_model=ShotDetailsResponse)
async def get_shot_details(
    project_id: UUID,
    shot_id: str,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    details_service: ProjectDetailsService = Depends(_get_project_details_service),
) -> ShotDetailsResponse:
    """Get detailed information for a specific shot including all related assets and continuity."""
    logger.info(
        "Fetching shot details",
        extra={"project_id": str(project_id), "shot_id": shot_id, "user_id": str(current_user_id)},
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    details = await details_service.get_shot_details(project_id, shot_id)

    if not details:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shot not found")

    logger.info("Shot details fetched", extra={"project_id": str(project_id), "shot_id": shot_id})

    return _to_shot_details_response(details)


@router.get(
    "/projects/{project_id}/prompts/{prompt_id}/details",
    response_model=PromptDetailsResponse,
)
async def get_prompt_details(
    project_id: UUID,
    prompt_id: str,
    current_user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    details_service: ProjectDetailsService = Depends(_get_project_details_service),
) -> PromptDetailsResponse:
    """Get the details and evolution of a prompt including versions and generated assets."""
    logger.info(
        "Fetching prompt details",
        extra={
            "project_id": str(project_id),
            "prompt_id": prompt_id,
            "user_id": str(current_user_id),
        },
    )
    await _check_project_access(project_id, current_user_id, project_repo)

    prompt_details = await details_service.get_prompt_details(project_id, prompt_id)

    logger.info(
        "Prompt details fetched",
        extra={"project_id": str(project_id), "prompt_id": prompt_id},
    )

    return PromptDetailsResponse(
        current=prompt_details.get("current", {}),
        versions=prompt_details.get("versions", []),
        generated_assets=prompt_details.get("generated_assets", []),
    )
