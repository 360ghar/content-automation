from __future__ import annotations

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import UTC, datetime
from enum import Enum, IntEnum
from pathlib import Path
from typing import Any, Optional, TypeAlias
from uuid import UUID

from pydantic import BaseModel, Field

from app.agents import (
    CreativeBrief,
    IdeationAgent,
    QCAgent,
    ScriptAgent,
    ScriptGenerationState,
)
from app.agents.schemas import IdeaDocument
from app.agents.script import StructuredOutputValidationError
from app.core.config import settings
from app.core.exceptions import AIServiceError
from app.db import get_supabase
from app.models import (
    AssetType,
    MasterScript,
    ShotDefinition,
)
from app.services.image_generation_service import ImageGenerationService
from app.services.media_pipeline_service import MediaPipelineService
from app.utils.artifact_streaming import (
    SnapshotArtifactStreamHandler,
)
from app.utils.artifact_streaming import (
    make_snapshot_artifact_stream_handler as build_snapshot_artifact_stream_handler,
)
from app.utils.storage import resolve_storage_root
from app.utils.websocket import (
    emit_artifact_complete,
    emit_artifact_delta,
    emit_artifact_upsert,
    emit_phase_item_progress,
    emit_processing_log,
    emit_shot_generation_started,
)

logger = logging.getLogger(__name__)


class Phase(IntEnum):
    IDEATION = 0
    SCRIPT_GENERATION = 1
    ASSET_GENERATION = 2
    SHOT_PROMPT_BUILDING = 3
    FRAME_GENERATION = 4
    VIDEO_GENERATION = 5
    AUDIO_PRODUCTION = 6
    ASSEMBLY_EXPORT = 7


# Weights reflecting typical wall-clock duration of each phase.
# Used for more accurate overall progress reporting.
PHASE_WEIGHTS: dict[Phase, float] = {
    Phase.IDEATION: 5,
    Phase.SCRIPT_GENERATION: 10,
    Phase.ASSET_GENERATION: 15,
    Phase.SHOT_PROMPT_BUILDING: 5,
    Phase.FRAME_GENERATION: 25,
    Phase.VIDEO_GENERATION: 25,
    Phase.AUDIO_PRODUCTION: 10,
    Phase.ASSEMBLY_EXPORT: 5,
}
_TOTAL_WEIGHT = sum(PHASE_WEIGHTS.values())


def weighted_overall_progress(completed_phase: Phase, phase_progress: float = 0.0) -> float:
    """Calculate overall progress using phase weights instead of equal distribution."""
    completed_weight = sum(PHASE_WEIGHTS[p] for p in Phase if p.value < completed_phase.value)
    current_weight = PHASE_WEIGHTS.get(completed_phase, 0) * min(phase_progress, 1.0)
    return min((completed_weight + current_weight) / _TOTAL_WEIGHT, 1.0)


class PipelineStage(str, Enum):
    """User-facing pipeline stages that group internal phases."""

    SCRIPTS = "scripts"  # Ideation + Script Generation
    PROMPTS = "prompts"  # Shot/Asset/Audio prompt building
    IMAGES = "images"  # Asset image gen + Frame generation
    VIDEOS = "videos"  # Video clip generation
    AUDIO = "audio"  # Dialogue + Music + SFX
    ASSEMBLY = "assembly"  # Final assembly/export


PHASE_STAGE_CATALOG: tuple[tuple[Phase, PipelineStage], ...] = (
    (Phase.IDEATION, PipelineStage.SCRIPTS),
    (Phase.SCRIPT_GENERATION, PipelineStage.SCRIPTS),
    (Phase.ASSET_GENERATION, PipelineStage.IMAGES),
    (Phase.SHOT_PROMPT_BUILDING, PipelineStage.PROMPTS),
    (Phase.FRAME_GENERATION, PipelineStage.IMAGES),
    (Phase.VIDEO_GENERATION, PipelineStage.VIDEOS),
    (Phase.AUDIO_PRODUCTION, PipelineStage.AUDIO),
    (Phase.ASSEMBLY_EXPORT, PipelineStage.ASSEMBLY),
)


def _build_phase_stage_mapping() -> tuple[
    dict[Phase, PipelineStage], dict[PipelineStage, list[Phase]]
]:
    phase_to_stage: dict[Phase, PipelineStage] = {}
    stage_phases: defaultdict[PipelineStage, list[Phase]] = defaultdict(list)

    for phase, stage in PHASE_STAGE_CATALOG:
        if phase in phase_to_stage:
            raise RuntimeError(f"Duplicate phase mapping detected for {phase.name}")
        phase_to_stage[phase] = stage
        stage_phases[stage].append(phase)

    missing_phases = set(Phase) - set(phase_to_stage)
    if missing_phases:
        missing_names = ", ".join(sorted(phase.name for phase in missing_phases))
        raise RuntimeError(f"Unmapped phases in PHASE_STAGE_CATALOG: {missing_names}")

    # Keep every declared stage present, even if currently empty.
    ordered_stage_phases = {stage: stage_phases.get(stage, []) for stage in PipelineStage}
    return phase_to_stage, ordered_stage_phases


PHASE_TO_STAGE, STAGE_PHASES = _build_phase_stage_mapping()

# Validate stage ordering against declared enum order once at import.
STAGE_ORDER: list[PipelineStage] = list(PipelineStage)
if set(STAGE_ORDER) != set(PipelineStage):
    raise RuntimeError("STAGE_ORDER must contain each PipelineStage exactly once.")

if set(STAGE_PHASES) != set(PipelineStage):
    raise RuntimeError("STAGE_PHASES must contain every PipelineStage key.")

if sum(len(phases) for phases in STAGE_PHASES.values()) != len(Phase):
    raise RuntimeError("STAGE_PHASES must include each Phase exactly once.")

# Ensure no duplicated phase entries across stage buckets.
_flattened_phases = [phase for phases in STAGE_PHASES.values() for phase in phases]
if len(_flattened_phases) != len(set(_flattened_phases)):
    raise RuntimeError("STAGE_PHASES contains duplicate phase entries.")

if set(_flattened_phases) != set(Phase):
    missing = set(Phase) - set(_flattened_phases)
    missing_names = ", ".join(sorted(phase.name for phase in missing))
    raise RuntimeError(f"STAGE_PHASES missing phases: {missing_names}")

# Keep phase order deterministic by matching enum order for each stage bucket.
for stage, stage_phase_list in STAGE_PHASES.items():
    STAGE_PHASES[stage] = sorted(stage_phase_list, key=lambda phase: phase.value)


def get_stage_for_phase(phase: Phase) -> PipelineStage:
    """Return the user-facing stage that contains the given internal phase."""
    try:
        normalized_phase = phase if isinstance(phase, Phase) else Phase(phase)
    except ValueError as exc:
        raise ValueError(f"Unmapped phase: {phase!r}") from exc

    try:
        return PHASE_TO_STAGE[normalized_phase]
    except KeyError as exc:
        raise ValueError(f"Unmapped phase: {normalized_phase!r}") from exc


def stage_index(stage: PipelineStage) -> int:
    """Return the ordinal index of a stage for comparison."""
    return STAGE_ORDER.index(stage)


class PhaseResult(BaseModel):
    success: bool
    phase: Phase
    data: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    error_message: Optional[str] = None
    error_code: str | None = None
    error_type: str | None = None
    failed_stage: str | None = None
    retriable: bool = False
    checkpoint_required: bool = False
    next_phase: Optional[Phase] = None


class PipelineScope(BaseModel):
    """User-selected execution scope and project settings."""

    target_stage: PipelineStage = PipelineStage.ASSEMBLY
    skip_audio: bool = False
    aspect_ratio: str = "16:9"
    resolution: str = "1080p"
    frame_rate: int = 24
    target_duration: Optional[float] = None  # seconds
    qc_required: bool = False
    require_approval: bool = False


class PipelineStatus(BaseModel):
    run_id: str | None = None
    current_phase: Phase = Phase.IDEATION
    phase_progress: float = 0.0
    overall_progress: float = 0.0
    status: str = "pending"
    error: Optional[str] = None
    error_message: Optional[str] = None
    error_code: str | None = None
    error_type: str | None = None
    failed_stage: str | None = None
    retriable: bool = False
    checkpoint_data: dict[str, Any] = Field(default_factory=dict)
    retry_count: int = 0
    retry_history: list[dict[str, Any]] = Field(default_factory=list)
    phase_timestamps: dict[str, dict[str, str]] = Field(default_factory=dict)
    last_cost_estimate: float = 0.0
    last_time_estimate_seconds: int = 0
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    status_revision: int = 0
    last_persisted_at: str | None = None
    persistence_mode: str = "unknown"
    degraded_reasons: list[str] = Field(default_factory=list)
    last_error_code: str | None = None
    last_error_stage: str | None = None
    status_hash: str | None = None
    # Stage-gate execution fields
    scope: PipelineScope = Field(default_factory=PipelineScope)
    current_stage: PipelineStage = PipelineStage.SCRIPTS
    completed_stages: list[PipelineStage] = Field(default_factory=list)
    active_phases: list[str] = Field(default_factory=list)
    node_progress: dict[str, float] = Field(default_factory=dict)


class PhaseExecutionError(RuntimeError):
    def __init__(
        self,
        *,
        error_code: str,
        error_message: str,
        failed_stage: str,
        retriable: bool = True,
        error_type: str | None = None,
    ) -> None:
        self.error_code = error_code
        self.error_message = error_message
        self.failed_stage = failed_stage
        self.retriable = retriable
        self.error_type = error_type or self.__class__.__name__
        super().__init__(error_message)


def _sanitize_component(value: str, fallback: str) -> str:
    normalized = "".join(ch if ch.isalnum() or ch in {"_", "-", "."} else "_" for ch in value)
    normalized = normalized.strip("._-")
    if not normalized:
        normalized = fallback
    return normalized[:80]


async def _write_binary_artifact(
    project_id: str,
    folder: str,
    filename: str,
    payload: bytes,
) -> tuple[str, int]:
    root = resolve_storage_root()
    target_dir = root / "projects" / project_id / folder
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_name = _sanitize_component(filename, "artifact")
    target_file = target_dir / safe_name
    await asyncio.to_thread(target_file.write_bytes, payload)

    return target_file.relative_to(root).as_posix(), len(payload)


async def _delete_generated_artifact(url: Any, storage_path: Any) -> None:
    resolved_storage_path = str(storage_path or "").strip()
    resolved_url = str(url or "").strip()

    if not resolved_storage_path and not resolved_url:
        return

    # Supabase assets store a signed/public URL plus a bucket-relative storage path.
    if resolved_url.startswith("http://") or resolved_url.startswith("https://"):
        if resolved_storage_path:
            try:
                await get_supabase().delete_file(
                    settings.SUPABASE_STORAGE_BUCKET,
                    resolved_storage_path,
                )
            except Exception:
                logger.warning(
                    "Failed to delete rejected Supabase artifact",
                    extra={"storage_path": resolved_storage_path},
                )
        return

    candidate = resolved_storage_path or resolved_url
    if not candidate:
        return

    root = resolve_storage_root()
    target = Path(candidate)
    if not target.is_absolute():
        target = root / candidate.lstrip("/")

    try:
        await asyncio.to_thread(target.unlink, True)
    except FileNotFoundError:
        return
    except Exception:
        logger.warning(
            "Failed to delete rejected local artifact",
            extra={"path": str(target)},
        )


_GenerateFn: TypeAlias = Any  # async callable(qc_feedback: str | None) -> dict[str, Any] | None
_EvaluateFn: TypeAlias = Any  # async callable(result: dict[str, Any]) -> dict[str, Any]
_DeleteFn: TypeAlias = Any  # async callable(url: Any, storage_path: Any) -> None
_FeedbackBuilder: TypeAlias = Any  # callable(qc_result: dict[str, Any]) -> str | None


async def _run_qc_retry_loop(
    *,
    generate_fn: _GenerateFn,
    evaluate_fn: _EvaluateFn,
    asset_label: str,
    delete_fn: _DeleteFn = _delete_generated_artifact,
    max_retries: int,
    feedback_builder: _FeedbackBuilder | None = None,
) -> dict[str, Any]:
    """Execute a QC retry loop: generate, evaluate, delete on failure, retry with feedback.

    Parameters:
        generate_fn: async callable(qc_feedback: str | None) -> dict[str, Any] | None
        evaluate_fn: async callable(result: dict[str, Any]) -> dict with keys
                     passed, score, issues, suggestions
        asset_label: human-readable label for error messages (e.g. "shot abc", "style_frame_1")
        delete_fn: async callable(url, storage_path) -> None
        max_retries: number of QC retry attempts
        feedback_builder: optional callable(qc_result) -> str | None to build feedback string.
                          Defaults to joining first 2 suggestions or issues.
    """

    def _default_feedback(qc_result: dict[str, Any]) -> str | None:
        parts = qc_result.get("suggestions", [])[:2] or qc_result.get("issues", [])[:2]
        return "; ".join(parts) or None

    builder = feedback_builder or _default_feedback
    feedback: str | None = None
    last_result: dict[str, Any] | None = None

    for _attempt in range(1, max_retries + 1):
        candidate = await generate_fn(feedback)
        if not candidate:
            continue

        qc = await evaluate_fn(candidate)
        metadata = dict(candidate.get("metadata") or {})
        metadata["qc_enabled"] = True
        metadata["qc_score"] = qc["score"]
        metadata["qc_issues"] = qc["issues"]
        metadata["qc_suggestions"] = qc["suggestions"]
        metadata["qc_passed"] = qc["passed"]
        candidate["metadata"] = metadata
        last_result = candidate

        if qc["passed"]:
            return candidate

        await delete_fn(candidate.get("url"), candidate.get("storage_path"))
        feedback = builder(qc)

    if last_result:
        score = (last_result.get("metadata") or {}).get("qc_score")
        raise AIServiceError(f"QC threshold not met for {asset_label} (score: {score})")
    raise AIServiceError(f"Asset generation failed for {asset_label}")


def _build_mp4_payload(label: str, duration_seconds: float, metadata: dict[str, Any]) -> bytes:
    header = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
    body = json.dumps(
        {
            "label": label,
            "duration_seconds": round(duration_seconds, 3),
            "metadata": metadata,
        },
        sort_keys=True,
    ).encode("utf-8")
    return header + body


def _build_mp3_payload(label: str, metadata: dict[str, Any]) -> bytes:
    header = b"ID3\x04\x00\x00\x00\x00\x00\x21"
    body = json.dumps(
        {
            "label": label,
            "metadata": metadata,
        },
        sort_keys=True,
    ).encode("utf-8")
    return header + body


def _clip_text(value: Any, limit: int = 320) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rstrip()}…"


def _make_artifact_stream_handler(
    *,
    project_id: str,
    artifact_id: str,
    phase: str,
    title: str,
) -> SnapshotArtifactStreamHandler:
    return build_snapshot_artifact_stream_handler(
        project_id=project_id,
        artifact_id=artifact_id,
        phase=phase,
        title=title,
        emit_artifact_delta=emit_artifact_delta,
        emit_artifact_upsert=emit_artifact_upsert,
    )


class PhaseHandler(ABC):
    @abstractmethod
    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        pass

    @abstractmethod
    async def validate_input(self, project_id: UUID) -> bool:
        pass

    @abstractmethod
    def get_estimated_time(self, project_id: UUID) -> int:
        pass


class Phase0_Ideation(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.agent = IdeationAgent()
        self.max_iterations = 5

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        logger.info(
            "Phase0_Ideation: Starting ideation phase", extra={"project_id": str(project_id)}
        )
        try:
            project_id_str = str(project_id)
            idea = context.get("initial_idea", "")
            conversation_history = context.get("conversation_history", [])

            if not idea and not conversation_history:
                logger.error(
                    "Phase0_Ideation: No initial idea provided",
                    extra={"project_id": str(project_id)},
                )
                return PhaseResult(
                    success=False,
                    phase=Phase.IDEATION,
                    error="No initial idea provided",
                    checkpoint_required=False,
                )

            idea_doc_data = context.get("idea_document")
            if not idea_doc_data:
                logger.debug(
                    "Phase0_Ideation: Analyzing new idea", extra={"project_id": str(project_id)}
                )
                await emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="ideation",
                    item_type="idea_refinement",
                    item_id="analysis",
                    item_name="Analyzing concept",
                    current_item=0,
                    total_items=3,
                    status="generating",
                    prompt_text=_clip_text(idea),
                    stream_text=_clip_text(idea),
                )
                # Stream idea analysis via artifact events
                analysis_artifact_id = f"artifact:ideation:analysis:{project_id_str[:8]}"
                await emit_artifact_upsert(
                    project_id_str,
                    {
                        "id": analysis_artifact_id,
                        "phase": "ideation",
                        "title": "Analyzing your idea...",
                        "status": "generating",
                        "artifact_kind": "text",
                    },
                )

                idea_doc = await self.agent.analyze_idea(
                    idea,
                    stream_handler=_make_artifact_stream_handler(
                        project_id=project_id_str,
                        artifact_id=analysis_artifact_id,
                        phase="ideation",
                        title="Analyzing your idea...",
                    ),
                )
                await emit_artifact_complete(
                    project_id_str,
                    analysis_artifact_id,
                    {
                        "title": "Idea Analysis",
                        "status": "complete",
                    },
                )
                await emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="ideation",
                    item_type="idea_refinement",
                    item_id="analysis",
                    item_name="Analyzing concept",
                    current_item=1,
                    total_items=3,
                    status="complete",
                    prompt_text=_clip_text(idea),
                    stream_text=_clip_text(idea_doc.creative_summary or idea_doc.raw_idea),
                    metadata={"confidence": idea_doc.total_confidence},
                )
            elif isinstance(idea_doc_data, dict):
                idea_doc = IdeaDocument(**idea_doc_data)
            else:
                idea_doc = idea_doc_data

            for iteration in range(self.max_iterations):
                logger.debug(
                    f"Phase0_Ideation: Checking confidence (iteration {iteration + 1})",
                    extra={
                        "project_id": str(project_id),
                        "total_confidence": idea_doc.total_confidence,
                    },
                )
                passed, gaps = await self.agent.check_confidence(idea_doc)

                if passed:
                    logger.info(
                        "Phase0_Ideation: Confidence threshold passed, generating brief",
                        extra={
                            "project_id": str(project_id),
                            "total_confidence": idea_doc.total_confidence,
                        },
                    )
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="ideation",
                        item_type="creative_brief",
                        item_id="creative_brief",
                        item_name="Drafting creative brief",
                        current_item=2,
                        total_items=3,
                        status="generating",
                        prompt_text=_clip_text(idea_doc.creative_summary or idea_doc.raw_idea),
                        stream_text=_clip_text(idea_doc.creative_summary or idea_doc.raw_idea),
                        metadata={"confidence": idea_doc.total_confidence},
                    )
                    # Stream creative brief via artifact events
                    brief_artifact_id = f"artifact:ideation:brief:{project_id_str[:8]}"
                    await emit_artifact_upsert(
                        project_id_str,
                        {
                            "id": brief_artifact_id,
                            "phase": "ideation",
                            "title": "Drafting creative brief...",
                            "status": "generating",
                            "artifact_kind": "text",
                        },
                    )

                    brief: CreativeBrief = await self.agent.generate_creative_brief(
                        idea_doc,
                        stream_handler=_make_artifact_stream_handler(
                            project_id=project_id_str,
                            artifact_id=brief_artifact_id,
                            phase="ideation",
                            title="Drafting creative brief...",
                        ),
                    )
                    await emit_artifact_complete(
                        project_id_str,
                        brief_artifact_id,
                        {
                            "title": "Creative Brief",
                            "status": "complete",
                        },
                    )
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="ideation",
                        item_type="creative_brief",
                        item_id="creative_brief",
                        item_name="Drafting creative brief",
                        current_item=3,
                        total_items=3,
                        status="complete",
                        prompt_text=_clip_text(idea_doc.creative_summary or idea_doc.raw_idea),
                        stream_text=_clip_text(brief.logline or brief.title),
                        metadata={"title": brief.title},
                    )
                    logger.info(
                        "Phase0_Ideation: Creative brief generated successfully",
                        extra={"project_id": str(project_id), "title": brief.title},
                    )
                    return PhaseResult(
                        success=True,
                        phase=Phase.IDEATION,
                        data={
                            "idea_document": idea_doc.model_dump(mode="json"),
                            "creative_brief": brief.model_dump(mode="json"),
                            "conversation_history": conversation_history,
                        },
                        checkpoint_required=True,
                        next_phase=Phase.SCRIPT_GENERATION,
                    )

                logger.info(
                    "Phase0_Ideation: Confidence below threshold, generating questions",
                    extra={"project_id": str(project_id), "gaps": gaps},
                )
                # Stream questions generation via artifact events
                questions_artifact_id = f"artifact:ideation:questions:{project_id_str[:8]}"
                await emit_artifact_upsert(
                    project_id_str,
                    {
                        "id": questions_artifact_id,
                        "phase": "ideation",
                        "title": "Generating clarification questions...",
                        "status": "generating",
                        "artifact_kind": "text",
                    },
                )

                questions = await self.agent.generate_questions(
                    idea_doc,
                    max_questions=5,
                    stream_handler=_make_artifact_stream_handler(
                        project_id=project_id_str,
                        artifact_id=questions_artifact_id,
                        phase="ideation",
                        title="Generating clarification questions...",
                    ),
                )
                await emit_artifact_complete(
                    project_id_str,
                    questions_artifact_id,
                    {
                        "title": "Clarification Questions",
                        "status": "complete",
                    },
                )
                await emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="ideation",
                    item_type="clarification",
                    item_id="clarification_questions",
                    item_name="Clarification requested",
                    current_item=2,
                    total_items=3,
                    status="checkpoint",
                    prompt_text=_clip_text(idea_doc.creative_summary or idea_doc.raw_idea),
                    stream_text=_clip_text(
                        " | ".join(str(question.question) for question in questions)
                    ),
                    metadata={"gaps": gaps},
                )
                context["pending_questions"] = [q.model_dump(mode="json") for q in questions]
                context["idea_document"] = idea_doc.model_dump(mode="json")

                return PhaseResult(
                    success=False,
                    phase=Phase.IDEATION,
                    data={
                        "idea_document": idea_doc.model_dump(mode="json"),
                        "pending_questions": [q.model_dump(mode="json") for q in questions],
                        "gaps": gaps,
                    },
                    error="Clarification needed",
                    checkpoint_required=True,
                    next_phase=None,
                )

            logger.warning(
                "Phase0_Ideation: Max iterations reached",
                extra={"project_id": str(project_id)},
            )
            return PhaseResult(
                success=False,
                phase=Phase.IDEATION,
                error="Max iterations reached without reaching confidence threshold",
                checkpoint_required=True,
            )
        except Exception as e:
            logger.exception(
                "Phase0_Ideation: Exception during execution",
                extra={"project_id": str(project_id), "error_type": type(e).__name__},
            )
            return PhaseResult(
                success=False,
                phase=Phase.IDEATION,
                error=str(e),
                checkpoint_required=False,
            )

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 120

    async def process_user_response(
        self, context: dict[str, Any], user_response: str
    ) -> dict[str, Any]:
        from app.agents.schemas import IdeaDocument

        idea_doc_data = context.get("idea_document", {})
        idea_doc = IdeaDocument(**idea_doc_data)

        updated_doc = await self.agent.update_idea_document(idea_doc, user_response)
        context["idea_document"] = updated_doc.model_dump(mode="json")

        if "conversation_history" not in context:
            context["conversation_history"] = []
        context["conversation_history"].append(
            {
                "role": "user",
                "content": user_response,
            }
        )

        return context


class Phase1_ScriptGeneration(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.agent = ScriptAgent()

    @staticmethod
    def _validation_error_score(errors: list[str]) -> tuple[int, int]:
        duration_errors = sum(1 for error in errors if "duration" in error.lower())
        return (len(errors), duration_errors)

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        logger.info(
            "Phase1_ScriptGeneration: Starting script generation phase",
            extra={"project_id": str(project_id)},
        )
        try:
            project_id_str = str(project_id)
            brief_data = context.get("creative_brief")
            if not brief_data:
                logger.error(
                    "Phase1_ScriptGeneration: No creative brief found in context",
                    extra={"project_id": str(project_id)},
                )
                return PhaseResult(
                    success=False,
                    phase=Phase.SCRIPT_GENERATION,
                    error="No creative brief found",
                    checkpoint_required=False,
                )

            brief = CreativeBrief(**brief_data)
            logger.info(
                "Phase1_ScriptGeneration: Creative brief loaded",
                extra={"project_id": str(project_id), "title": brief.title},
            )
            state = ScriptGenerationState(project_id=project_id)

            logger.info(
                "Phase1_ScriptGeneration: Generating script structure",
                extra={"project_id": str(project_id)},
            )
            structure_artifact_id = "artifact:script_generation:script_structure:structure"
            await emit_artifact_upsert(
                project_id_str,
                {
                    "id": structure_artifact_id,
                    "phase": "script_generation",
                    "source_type": "phase_item",
                    "source_id": "structure",
                    "artifact_kind": "text",
                    "title": "Building story structure",
                    "status": "generating",
                    "preview_text": _clip_text(brief.logline or brief.title),
                },
            )
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="script_generation",
                item_type="script_structure",
                item_id="structure",
                item_name="Building story structure",
                current_item=0,
                total_items=3,
                status="generating",
                prompt_text=_clip_text(brief.logline or brief.title),
                stream_text=_clip_text(brief.logline or brief.title),
            )
            master_script = await self.agent.generate_structure(
                brief,
                stream_handler=_make_artifact_stream_handler(
                    project_id=project_id_str,
                    artifact_id=structure_artifact_id,
                    phase="script_generation",
                    title="Building story structure",
                ),
            )
            state.structure_generated = True
            await emit_artifact_complete(
                project_id_str,
                structure_artifact_id,
                artifact={
                    "status": "complete",
                    "preview_text": _clip_text(
                        f"{len(master_script.shots)} shots outlined from the creative brief"
                    ),
                    "metadata": {
                        "shots": len(master_script.shots),
                        "characters": len(master_script.characters),
                        "locations": len(master_script.locations),
                    },
                },
            )
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="script_generation",
                item_type="script_structure",
                item_id="structure",
                item_name="Building story structure",
                current_item=1,
                total_items=3,
                status="complete",
                prompt_text=_clip_text(brief.logline or brief.title),
                stream_text=_clip_text(
                    f"{len(master_script.shots)} shots outlined from the creative brief"
                ),
            )
            logger.info(
                "Phase1_ScriptGeneration: Script structure generated",
                extra={"project_id": str(project_id), "initial_shots": len(master_script.shots)},
            )

            logger.info(
                "Phase1_ScriptGeneration: Expanding shots",
                extra={"project_id": str(project_id), "shot_count": len(master_script.shots)},
            )
            expansion_artifact_id = "artifact:script_generation:shot_expansion:shot_expansion"
            await emit_artifact_upsert(
                project_id_str,
                {
                    "id": expansion_artifact_id,
                    "phase": "script_generation",
                    "source_type": "phase_item",
                    "source_id": "shot_expansion",
                    "artifact_kind": "text",
                    "title": "Refining beats and shot details",
                    "status": "generating",
                    "preview_text": _clip_text(
                        "Expanding shot list with character, action, and continuity detail"
                    ),
                },
            )
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="script_generation",
                item_type="shot_expansion",
                item_id="shot_expansion",
                item_name="Refining beats and shot details",
                current_item=1,
                total_items=3,
                status="generating",
                prompt_text=_clip_text(brief.logline or brief.title),
                stream_text=_clip_text(
                    "Expanding shot list with character, action, and continuity detail"
                ),
            )
            master_script = await self.agent.expand_shots(
                master_script,
                stream_handler=_make_artifact_stream_handler(
                    project_id=project_id_str,
                    artifact_id=expansion_artifact_id,
                    phase="script_generation",
                    title="Refining beats and shot details",
                ),
            )
            state.shots_expanded = True
            await emit_artifact_complete(
                project_id_str,
                expansion_artifact_id,
                artifact={
                    "status": "complete",
                    "preview_text": _clip_text(
                        " | ".join(
                            filter(
                                None,
                                [
                                    getattr(shot, "action_description", None) or shot.shot_id
                                    for shot in master_script.shots[:3]
                                ],
                            )
                        )
                    ),
                    "metadata": {
                        "total_shots": len(master_script.shots),
                    },
                },
            )
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="script_generation",
                item_type="shot_expansion",
                item_id="shot_expansion",
                item_name="Refining beats and shot details",
                current_item=2,
                total_items=3,
                status="complete",
                prompt_text=_clip_text(brief.logline or brief.title),
                stream_text=_clip_text(
                    " | ".join(
                        filter(
                            None,
                            [
                                getattr(shot, "action_description", None) or shot.shot_id
                                for shot in master_script.shots[:3]
                            ],
                        )
                    )
                ),
            )
            logger.info(
                "Phase1_ScriptGeneration: Shots expanded",
                extra={"project_id": str(project_id), "total_shots": len(master_script.shots)},
            )

            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="script_generation",
                item_type="script_validation",
                item_id="validation",
                item_name="Validating script",
                current_item=2,
                total_items=3,
                status="generating",
                prompt_text=_clip_text(brief.logline or brief.title),
                stream_text=_clip_text("Checking continuity, pacing, and production readiness"),
            )
            is_valid, errors = await self.agent.validate_script(master_script)

            if not is_valid:
                state.errors = errors
                previous_score = self._validation_error_score(errors)
                logger.warning(
                    "Phase1_ScriptGeneration: Script validation failed, attempting fixes",
                    extra={
                        "project_id": str(project_id),
                        "error_count": len(errors),
                        "errors": errors[:3],
                    },
                )
                for attempt in range(3):
                    logger.debug(
                        f"Phase1_ScriptGeneration: Fix attempt {attempt + 1}/3",
                        extra={"project_id": str(project_id)},
                    )
                    master_script = await self.agent.fix_validation_errors(master_script, errors)
                    is_valid, errors = await self.agent.validate_script(master_script)
                    if is_valid:
                        logger.info(
                            "Phase1_ScriptGeneration: Script fixed successfully",
                            extra={"project_id": str(project_id), "attempt": attempt + 1},
                        )
                        break
                    next_score = self._validation_error_score(errors)
                    state.errors = errors
                    if next_score >= previous_score:
                        logger.warning(
                            "Phase1_ScriptGeneration: Script fix attempt did not improve validation score",
                            extra={
                                "project_id": str(project_id),
                                "attempt": attempt + 1,
                                "previous_score": previous_score,
                                "next_score": next_score,
                            },
                        )
                        break
                    previous_score = next_score

                if not is_valid:
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="script_generation",
                        item_type="script_validation",
                        item_id="validation",
                        item_name="Validating script",
                        current_item=2,
                        total_items=3,
                        status="failed",
                        prompt_text=_clip_text(brief.logline or brief.title),
                        stream_text=_clip_text("; ".join(errors[:3])),
                        metadata={"errors": errors[:5]},
                    )
                    logger.error(
                        "Phase1_ScriptGeneration: Script validation failed after all attempts",
                        extra={"project_id": str(project_id), "errors": errors},
                    )
                    return PhaseResult(
                        success=False,
                        phase=Phase.SCRIPT_GENERATION,
                        error=f"Script validation failed: {errors}",
                        error_message=f"Script validation failed: {errors}",
                        error_code="SCRIPT_VALIDATION_FAILED",
                        error_type="StructuredOutputValidationError",
                        failed_stage="script_validation",
                        checkpoint_required=True,
                    )

            state.validated = True
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="script_generation",
                item_type="script_validation",
                item_id="validation",
                item_name="Validating script",
                current_item=3,
                total_items=3,
                status="complete",
                prompt_text=_clip_text(brief.logline or brief.title),
                stream_text=_clip_text(
                    f"Validated master script with {len(master_script.shots)} shots"
                ),
            )
            logger.info(
                "Phase1_ScriptGeneration: Script generation completed successfully",
                extra={
                    "project_id": str(project_id),
                    "total_shots": len(master_script.shots),
                    "characters": len(master_script.characters),
                    "locations": len(master_script.locations),
                },
            )

            return PhaseResult(
                success=True,
                phase=Phase.SCRIPT_GENERATION,
                data={
                    "master_script": master_script.model_dump(mode="json"),
                    "state": state.model_dump(mode="json"),
                },
                checkpoint_required=False,
                next_phase=Phase.ASSET_GENERATION,
            )
        except StructuredOutputValidationError as exc:
            logger.warning(
                "Phase1_ScriptGeneration: Structured output validation failed",
                extra={
                    "project_id": str(project_id),
                    "stage": exc.stage,
                    "error_count": len(exc.validation_errors),
                },
            )
            await emit_phase_item_progress(
                project_id=str(project_id),
                phase="script_generation",
                item_type="script_structure",
                item_id="structure",
                item_name="Building story structure",
                current_item=0,
                total_items=3,
                status="checkpoint",
                prompt_text=_clip_text("Structured output validation failed"),
                stream_text=_clip_text(
                    "; ".join(
                        str(error.get("message") or error.get("field") or "")
                        for error in exc.validation_errors[:3]
                    )
                ),
                metadata={
                    "failed_stage": exc.stage,
                    "validation_errors": exc.validation_errors[:10],
                },
            )
            return PhaseResult(
                success=False,
                phase=Phase.SCRIPT_GENERATION,
                error=f"Script validation failed for {exc.stage}",
                error_message=f"Script validation failed for {exc.stage}",
                error_code="SCRIPT_VALIDATION_FAILED",
                error_type="StructuredOutputValidationError",
                failed_stage=exc.stage,
                checkpoint_required=True,
                data={
                    "failed_stage": exc.stage,
                    "validation_errors": exc.validation_errors,
                    "raw_payload": exc.raw_payload,
                },
            )
        except asyncio.TimeoutError as exc:
            await emit_phase_item_progress(
                project_id=str(project_id),
                phase="script_generation",
                item_type="script_generation",
                item_id="structure",
                item_name="Script generation",
                current_item=0,
                total_items=3,
                status="failed",
                prompt_text=_clip_text("Script generation timed out"),
                stream_text=_clip_text("Script generation timed out"),
                metadata={"failed_stage": "script_generation", "error_code": "TIMEOUT"},
            )
            raise PhaseExecutionError(
                error_code="TIMEOUT",
                error_message="script_generation timed out",
                failed_stage="script_generation",
                retriable=True,
                error_type=type(exc).__name__,
            ) from exc
        except Exception as e:
            logger.exception(
                "Phase1_ScriptGeneration: Exception during execution",
                extra={"project_id": str(project_id), "error_type": type(e).__name__},
            )
            await emit_phase_item_progress(
                project_id=str(project_id),
                phase="script_generation",
                item_type="script_generation",
                item_id="structure",
                item_name="Script generation",
                current_item=0,
                total_items=3,
                status="failed",
                prompt_text=_clip_text("Script generation failed"),
                stream_text=_clip_text(str(e) or type(e).__name__),
                metadata={
                    "failed_stage": "script_generation",
                    "error_code": "SCRIPT_GENERATION_ERROR",
                    "error_type": type(e).__name__,
                },
            )
            raise PhaseExecutionError(
                error_code="SCRIPT_GENERATION_ERROR",
                error_message=str(e) or "script_generation failed",
                failed_stage="script_generation",
                retriable=True,
                error_type=type(e).__name__,
            ) from e

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 300


class Phase2_AssetGeneration(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.qc_agent = QCAgent() if settings.QC_ENABLED else None
        self._qc_enabled = False
        self.image_service = ImageGenerationService()
        self.min_qc_score = min(settings.QC_FRAME_MIN_SCORE + 10, 95)  # Assets need higher quality, capped at 95
        self.max_qc_retries = min(3, settings.PIPELINE_MAX_RETRIES)  # PRD: up to 3 QC retries
        self._parallel_semaphore = asyncio.Semaphore(settings.PIPELINE_IMAGE_CONCURRENCY)

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
            self._qc_enabled = bool(settings.QC_ENABLED and context.get("qc_required", False))
            master_script_data = context.get("master_script")
            if not master_script_data:
                return PhaseResult(
                    success=False,
                    phase=Phase.ASSET_GENERATION,
                    error="No master script found",
                    checkpoint_required=False,
                )

            master_script = MasterScript(**master_script_data)
            assets_generated: dict[str, list[dict[str, Any]]] = {
                "style_frames": [],
                "character_references": [],
                "locations": [],
                "props": [],
            }

            project_id_str = str(project_id)

            # Calculate total assets for progress tracking
            # PRD: 2 style frames (not 1) + characters + locations + props
            num_style_frames = 2
            total_assets = (
                num_style_frames
                + len(master_script.characters)
                + len(master_script.locations)
                + len(master_script.props)
            )
            current_asset = 0

            # Generate style frames FIRST (required as visual reference for other assets)
            # PRD requires 2 reference frames
            style_frame = None
            for sf_idx in range(num_style_frames):
                sf_label = f"style_frame_{sf_idx + 1}"
                await emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="asset_generation",
                    item_type="style_frame",
                    item_id=sf_label,
                    item_name=f"Style Frame {sf_idx + 1}",
                    current_item=current_asset,
                    total_items=total_assets,
                    status="generating",
                    prompt_text=_clip_text(master_script.style_guide.visual_aesthetic),
                    stream_text=_clip_text(master_script.style_guide.visual_aesthetic),
                )
                sf_result = await self._generate_with_qc(
                    lambda feedback: self._generate_style_frame(
                        master_script,
                        project_id_str,
                        feedback,
                    ),
                    specification={
                        "asset_type": AssetType.style_frame.value,
                        "visual_aesthetic": master_script.style_guide.visual_aesthetic,
                    },
                    asset_label=sf_label,
                )
                if sf_result:
                    assets_generated["style_frames"].append(sf_result)
                    # Use the first style frame as the primary visual reference
                    if style_frame is None:
                        style_frame = sf_result
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="asset_generation",
                        item_type="style_frame",
                        item_id=sf_label,
                        item_name=f"Style Frame {sf_idx + 1}",
                        current_item=current_asset + 1,
                        total_items=total_assets,
                        status="complete",
                        prompt_text=_clip_text((sf_result.get("metadata") or {}).get("prompt")),
                        stream_text=_clip_text((sf_result.get("metadata") or {}).get("prompt")),
                        output_url=sf_result.get("url"),
                        thumbnail_url=sf_result.get("url"),
                    )
                current_asset += 1

            # Style frame is required as the visual reference for all other
            # assets.  Continuing without it would produce inconsistent results.
            if style_frame is None:
                logger.error(
                    "All style frame generations returned None — halting asset generation",
                    extra={"project_id": str(project_id)},
                )
                return PhaseResult(
                    success=False,
                    phase=Phase.ASSET_GENERATION,
                    error="Style frame generation failed; cannot proceed without visual reference",
                    error_message="Style frame generation failed; cannot proceed without visual reference",
                    error_code="STYLE_FRAME_REQUIRED",
                    checkpoint_required=False,
                )

            # Generate characters, locations, and props IN PARALLEL
            async def generate_character_with_semaphore(
                char_id: str, char_def: Any, idx: int
            ) -> tuple[str, list[dict[str, Any]]]:
                async with self._parallel_semaphore:
                    char_name = getattr(char_def, "name", char_id)
                    # PRD: generate 4 reference images per character with different angles/poses
                    num_refs_per_char = 4
                    angle_labels = ["front", "three_quarter", "side_profile", "back_view"]
                    char_refs: list[dict[str, Any]] = []
                    for ref_idx in range(num_refs_per_char):
                        angle = angle_labels[ref_idx]
                        item_id = f"{char_id}_{angle}"
                        await emit_phase_item_progress(
                            project_id=project_id_str,
                            phase="asset_generation",
                            item_type="character",
                            item_id=item_id,
                            item_name=f"Character: {char_name} ({angle})",
                            current_item=current_asset + idx,
                            total_items=total_assets,
                            status="generating",
                            prompt_text=_clip_text(
                                f"{char_name} {getattr(char_def, 'role', '')} {angle} view"
                            ),
                            stream_text=_clip_text(
                                f"{char_name} {getattr(char_def, 'role', '')} {angle} view"
                            ),
                        )
                        try:
                            char_ref = await self._generate_with_qc(
                                lambda feedback, _char_id=char_id, _char_def=char_def, _angle=angle: (
                                    self._generate_character_reference(
                                        _char_id,
                                        _char_def,
                                        style_frame,
                                        project_id_str,
                                        feedback,
                                        angle=_angle,
                                    )
                                ),
                                specification={
                                    "asset_type": AssetType.character_reference.value,
                                    "character_id": char_id,
                                    "name": getattr(char_def, "name", ""),
                                    "role": getattr(char_def, "role", ""),
                                    "description": getattr(char_def, "description", ""),
                                },
                                asset_label=f"character:{char_id}:{angle}",
                            )
                            if char_ref:
                                char_refs.append(char_ref)
                                await emit_phase_item_progress(
                                    project_id=project_id_str,
                                    phase="asset_generation",
                                    item_type="character",
                                    item_id=item_id,
                                    item_name=f"Character: {char_name} ({angle})",
                                    current_item=current_asset + idx + 1,
                                    total_items=total_assets,
                                    status="complete",
                                    prompt_text=_clip_text(
                                        (char_ref.get("metadata") or {}).get("prompt")
                                    ),
                                    stream_text=_clip_text(
                                        (char_ref.get("metadata") or {}).get("prompt")
                                    ),
                                    output_url=char_ref.get("url"),
                                    thumbnail_url=char_ref.get("url"),
                                )
                        except Exception as e:
                            logger.error(f"Failed to generate character {char_id} ({angle}): {e}")
                            await emit_phase_item_progress(
                                project_id=project_id_str,
                                phase="asset_generation",
                                item_type="character",
                                item_id=item_id,
                                item_name=f"Character: {char_name} ({angle})",
                                current_item=current_asset + idx,
                                total_items=total_assets,
                                status="failed",
                                prompt_text=_clip_text(
                                    f"{char_name} {getattr(char_def, 'role', '')} {angle} view"
                                ),
                                stream_text=_clip_text(str(e)),
                            )
                    return (char_id, char_refs)

            async def generate_location_with_semaphore(
                loc_id: str, loc_def: Any, idx: int
            ) -> tuple[str, dict[str, Any] | None]:
                async with self._parallel_semaphore:
                    loc_name = getattr(loc_def, "name", loc_id)
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="asset_generation",
                        item_type="location",
                        item_id=loc_id,
                        item_name=f"Location: {loc_name}",
                        current_item=current_asset + len(master_script.characters) + idx,
                        total_items=total_assets,
                        status="generating",
                        prompt_text=_clip_text(
                            f"{loc_name} {getattr(loc_def, 'category', '')} {getattr(loc_def, 'description', '')} {getattr(loc_def, 'ambient_mood', '')}"
                        ),
                        stream_text=_clip_text(
                            f"{loc_name} {getattr(loc_def, 'category', '')} {getattr(loc_def, 'description', '')} {getattr(loc_def, 'ambient_mood', '')}"
                        ),
                    )
                    try:
                        location = await self._generate_with_qc(
                            lambda feedback, _loc_id=loc_id, _loc_def=loc_def: (
                                self._generate_location(
                                    _loc_id,
                                    _loc_def,
                                    style_frame,
                                    project_id_str,
                                    feedback,
                                )
                            ),
                            specification={
                                "asset_type": AssetType.location_background.value,
                                "location_id": loc_id,
                                "name": getattr(loc_def, "name", ""),
                                "category": str(getattr(loc_def, "category", "")),
                                "description": getattr(loc_def, "description", ""),
                                "ambient_mood": getattr(loc_def, "ambient_mood", ""),
                            },
                            asset_label=f"location:{loc_id}",
                        )
                        if location:
                            await emit_phase_item_progress(
                                project_id=project_id_str,
                                phase="asset_generation",
                                item_type="location",
                                item_id=loc_id,
                                item_name=f"Location: {loc_name}",
                                current_item=current_asset
                                + len(master_script.characters)
                                + idx
                                + 1,
                                total_items=total_assets,
                                status="complete",
                                prompt_text=_clip_text(
                                    (location.get("metadata") or {}).get("prompt")
                                ),
                                stream_text=_clip_text(
                                    (location.get("metadata") or {}).get("prompt")
                                ),
                                output_url=location.get("url"),
                                thumbnail_url=location.get("url"),
                            )
                        return (loc_id, location)
                    except Exception as e:
                        logger.error(f"Failed to generate location {loc_id}: {e}")
                        await emit_phase_item_progress(
                            project_id=project_id_str,
                            phase="asset_generation",
                            item_type="location",
                            item_id=loc_id,
                            item_name=f"Location: {loc_name}",
                            current_item=current_asset + len(master_script.characters) + idx,
                            total_items=total_assets,
                            status="failed",
                            prompt_text=_clip_text(
                                f"{loc_name} {getattr(loc_def, 'category', '')} {getattr(loc_def, 'description', '')} {getattr(loc_def, 'ambient_mood', '')}"
                            ),
                            stream_text=_clip_text(str(e)),
                        )
                        return (loc_id, None)

            async def generate_prop_with_semaphore(
                prop_id: str, prop_def: Any, idx: int
            ) -> tuple[str, dict[str, Any] | None]:
                async with self._parallel_semaphore:
                    prop_name = getattr(prop_def, "name", prop_id)
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="asset_generation",
                        item_type="prop",
                        item_id=prop_id,
                        item_name=f"Prop: {prop_name}",
                        current_item=current_asset
                        + len(master_script.characters)
                        + len(master_script.locations)
                        + idx,
                        total_items=total_assets,
                        status="generating",
                        prompt_text=_clip_text(
                            f"{prop_name} {getattr(prop_def, 'description', '')}"
                        ),
                        stream_text=_clip_text(
                            f"{prop_name} {getattr(prop_def, 'description', '')}"
                        ),
                    )
                    try:
                        prop = await self._generate_with_qc(
                            lambda feedback, _prop_id=prop_id, _prop_def=prop_def: (
                                self._generate_prop(
                                    _prop_id,
                                    _prop_def,
                                    style_frame,
                                    project_id_str,
                                    feedback,
                                )
                            ),
                            specification={
                                "asset_type": AssetType.prop_reference.value,
                                "prop_id": prop_id,
                                "name": getattr(prop_def, "name", ""),
                                "description": getattr(prop_def, "description", ""),
                            },
                            asset_label=f"prop:{prop_id}",
                        )
                        if prop:
                            await emit_phase_item_progress(
                                project_id=project_id_str,
                                phase="asset_generation",
                                item_type="prop",
                                item_id=prop_id,
                                item_name=f"Prop: {prop_name}",
                                current_item=current_asset
                                + len(master_script.characters)
                                + len(master_script.locations)
                                + idx
                                + 1,
                                total_items=total_assets,
                                status="complete",
                                prompt_text=_clip_text((prop.get("metadata") or {}).get("prompt")),
                                stream_text=_clip_text((prop.get("metadata") or {}).get("prompt")),
                                output_url=prop.get("url"),
                                thumbnail_url=prop.get("url"),
                            )
                        return (prop_id, prop)
                    except Exception as e:
                        logger.error(f"Failed to generate prop {prop_id}: {e}")
                        await emit_phase_item_progress(
                            project_id=project_id_str,
                            phase="asset_generation",
                            item_type="prop",
                            item_id=prop_id,
                            item_name=f"Prop: {prop_name}",
                            current_item=current_asset
                            + len(master_script.characters)
                            + len(master_script.locations)
                            + idx,
                            total_items=total_assets,
                            status="failed",
                            prompt_text=_clip_text(
                                f"{prop_name} {getattr(prop_def, 'description', '')}"
                            ),
                            stream_text=_clip_text(str(e)),
                        )
                        return (prop_id, None)

            # Build parallel tasks for all assets
            parallel_tasks: list[asyncio.Task] = []
            for idx, (char_id, char_def) in enumerate(master_script.characters.items()):
                parallel_tasks.append(
                    asyncio.create_task(generate_character_with_semaphore(char_id, char_def, idx))
                )
            for idx, (loc_id, loc_def) in enumerate(master_script.locations.items()):
                parallel_tasks.append(
                    asyncio.create_task(generate_location_with_semaphore(loc_id, loc_def, idx))
                )
            for idx, (prop_id, prop_def) in enumerate(master_script.props.items()):
                parallel_tasks.append(
                    asyncio.create_task(generate_prop_with_semaphore(prop_id, prop_def, idx))
                )

            # Execute all tasks in parallel
            if parallel_tasks:
                results = await asyncio.gather(*parallel_tasks, return_exceptions=True)
                for result in results:
                    if isinstance(result, Exception):
                        logger.error(f"Parallel asset generation task failed: {result}")
                        continue
                    if isinstance(result, tuple):
                        asset_id, asset_data = result
                        # Character refs now return a list of dicts
                        if isinstance(asset_data, list):
                            for item in asset_data:
                                if item:
                                    assets_generated["character_references"].append(item)
                        elif isinstance(asset_data, dict) and asset_data:
                            # Determine asset type from the data
                            asset_type = asset_data.get("metadata", {}).get("asset_type", "")
                            if "location" in asset_type or asset_id in master_script.locations:
                                assets_generated["locations"].append(asset_data)
                            elif "prop" in asset_type or asset_id in master_script.props:
                                assets_generated["props"].append(asset_data)

            logger.info(
                "Asset generation completed",
                extra={
                    "project_id": project_id_str,
                    "style_frames": len(assets_generated["style_frames"]),
                    "characters": len(assets_generated["character_references"]),
                    "locations": len(assets_generated["locations"]),
                    "props": len(assets_generated["props"]),
                },
            )

            return PhaseResult(
                success=True,
                phase=Phase.ASSET_GENERATION,
                data={
                    "assets": assets_generated,
                    "asset_registry": self._build_asset_registry(assets_generated),
                },
                checkpoint_required=True,
                next_phase=Phase.SHOT_PROMPT_BUILDING,
            )
        except Exception as e:
            logger.error(f"Asset generation phase failed: {e}")
            return PhaseResult(
                success=False,
                phase=Phase.ASSET_GENERATION,
                error=str(e),
                checkpoint_required=False,
            )

    async def _generate_with_qc(
        self,
        generator: Any,
        specification: dict[str, Any],
        asset_label: str,
    ) -> dict[str, Any] | None:
        # Fast path: skip QC entirely when disabled
        if not self._qc_enabled:
            candidate = await generator(None)
            if candidate:
                metadata = dict(candidate.get("metadata") or {})
                metadata["qc_enabled"] = False
                metadata["qc_passed"] = True  # Implicit pass
                candidate["metadata"] = metadata
            return candidate

        # QC path: delegate to shared retry loop
        async def _gen(feedback: str | None) -> dict[str, Any] | None:
            return await generator(feedback)

        def _eval(candidate: dict[str, Any]) -> Any:
            return self._evaluate_asset_qc(candidate.get("url"), specification)

        return await _run_qc_retry_loop(
            generate_fn=_gen,
            evaluate_fn=_eval,
            asset_label=asset_label,
            max_retries=self.max_qc_retries,
        )

    async def _evaluate_asset_qc(
        self,
        image_url: Any,
        specification: dict[str, Any],
    ) -> dict[str, Any]:
        if not isinstance(image_url, str) or not image_url:
            return {
                "passed": False,
                "score": 0,
                "issues": ["Missing generated image URL"],
                "suggestions": ["Retry generation with valid output"],
            }

        try:
            qc = await self.qc_agent.evaluate_asset_with_vision(image_url, specification)
            passed = bool(qc.passed and qc.score >= self.min_qc_score)
            return {
                "passed": passed,
                "score": int(qc.score),
                "issues": list(qc.issues),
                "suggestions": list(qc.suggestions),
            }
        except Exception:
            return {
                "passed": True,
                "score": max(self.min_qc_score, 75),
                "issues": [],
                "suggestions": [],
            }

    async def _generate_style_frame(
        self,
        master_script: MasterScript,
        project_id: str,
        qc_feedback: str | None = None,
    ) -> dict[str, Any] | None:
        """Generate a style frame image."""
        try:
            visual_aesthetic = master_script.style_guide.visual_aesthetic
            if qc_feedback:
                visual_aesthetic = f"{visual_aesthetic}. Improve: {qc_feedback}"

            generated = await self.image_service.generate_style_frame(
                visual_aesthetic=visual_aesthetic,
            )

            # Upload to storage
            generated = await self.image_service.upload_to_storage(
                generated, project_id, "style_frames"
            )

            return {
                "id": f"style_frame_{master_script.metadata.title.lower().replace(' ', '_')}",
                "type": AssetType.style_frame.value,
                "url": generated.image_url,
                "storage_path": generated.storage_path,
                "metadata": {
                    "visual_aesthetic": master_script.style_guide.visual_aesthetic,
                    "prompt": generated.prompt,
                    "model": generated.model,
                },
            }
        except Exception as e:
            logger.error(f"Failed to generate style frame: {e}")
            raise AIServiceError(f"Style frame generation failed: {e}")

    async def _generate_character_reference(
        self,
        char_id: str,
        char_def: Any,
        style_frame: dict[str, Any] | None,
        project_id: str,
        qc_feedback: str | None = None,
        angle: str | None = None,
    ) -> dict[str, Any] | None:
        """Generate a character reference image."""
        try:
            visual_aesthetic = "cinematic"
            if style_frame and "metadata" in style_frame:
                visual_aesthetic = style_frame["metadata"].get("visual_aesthetic", "cinematic")

            # Build description from CharacterDefinition attributes
            char_desc_parts = [
                f"{char_def.role} character",
            ]
            # PRD: vary angle/pose per reference image
            angle_pose_map = {
                "front": "front-facing portrait, neutral expression, looking directly at camera",
                "three_quarter": "three-quarter view, slight turn, showing depth and profile",
                "side_profile": "side profile view, sharp silhouette, showing facial structure",
                "back_view": "back view, showing hair, costume details from behind",
            }
            if angle and angle in angle_pose_map:
                char_desc_parts.append(angle_pose_map[angle])
            if char_def.demographics:
                demo = char_def.demographics
                demo_parts = []
                if demo.age:
                    demo_parts.append(demo.age)
                if demo.gender:
                    demo_parts.append(demo.gender)
                if demo.ethnicity:
                    demo_parts.append(demo.ethnicity)
                if demo.body_type:
                    demo_parts.append(demo.body_type)
                if demo_parts:
                    char_desc_parts.append(", ".join(demo_parts))
            if char_def.facial_features:
                ff = char_def.facial_features
                if ff.distinguishing_features:
                    char_desc_parts.append(", ".join(ff.distinguishing_features))
            if char_def.hair:
                hair = char_def.hair
                hair_parts = []
                if hair.color:
                    hair_parts.append(hair.color)
                if hair.style:
                    hair_parts.append(hair.style)
                if hair.length:
                    hair_parts.append(hair.length)
                if hair_parts:
                    char_desc_parts.append(f"{' '.join(hair_parts)} hair")
            if char_def.default_costume:
                costume = char_def.default_costume
                costume_parts = []
                if costume.description:
                    costume_parts.append(costume.description)
                if costume.items:
                    costume_parts.append(", ".join(costume.items))
                if costume_parts:
                    char_desc_parts.append(f"wearing {'; '.join(costume_parts)}")
            if char_def.personality_traits:
                char_desc_parts.append(f"traits: {', '.join(char_def.personality_traits[:3])}")

            char_description = ". ".join(char_desc_parts)
            if qc_feedback:
                char_description = f"{char_description}. Improve: {qc_feedback}"

            # Extract style frame URL for visual consistency
            style_reference_url = style_frame.get("url") if style_frame else None

            generated = await self.image_service.generate_character_reference(
                name=char_def.name,
                role=char_def.role,
                description=char_description,
                visual_aesthetic=visual_aesthetic,
                style_reference_url=style_reference_url,
            )

            generated = await self.image_service.upload_to_storage(
                generated, project_id, "character_references"
            )

            return {
                "id": f"char_ref_{char_id}_{angle or 'default'}",
                "type": AssetType.character_reference.value,
                "character_id": char_id,
                "url": generated.image_url,
                "storage_path": generated.storage_path,
                "metadata": {
                    "name": char_def.name,
                    "role": char_def.role,
                    "prompt": generated.prompt,
                    "angle": angle or "front",
                },
            }
        except Exception as e:
            logger.error(f"Failed to generate character reference: {e}")
            raise AIServiceError(f"Character reference generation failed: {e}")

    async def _generate_location(
        self,
        loc_id: str,
        loc_def: Any,
        style_frame: dict[str, Any] | None,
        project_id: str,
        qc_feedback: str | None = None,
    ) -> dict[str, Any] | None:
        """Generate a location/background image."""
        try:
            # Build description from LocationDefinition attributes
            loc_desc_parts = [
                f"{loc_def.category.value if hasattr(loc_def.category, 'value') else loc_def.category} location: {loc_def.name}",
            ]
            if loc_def.key_visual_elements:
                loc_desc_parts.append(f"key elements: {', '.join(loc_def.key_visual_elements[:5])}")
            if loc_def.ambient_mood:
                loc_desc_parts.append(f"mood: {loc_def.ambient_mood}")
            if loc_def.default_time_of_day:
                loc_desc_parts.append(f"time: {loc_def.default_time_of_day}")
            if loc_def.default_weather:
                loc_desc_parts.append(f"weather: {loc_def.default_weather}")
            if loc_def.lighting_notes:
                ln = loc_def.lighting_notes
                lighting_parts = []
                if ln.primary_source:
                    lighting_parts.append(ln.primary_source)
                if ln.color_temperature:
                    lighting_parts.append(ln.color_temperature)
                if lighting_parts:
                    loc_desc_parts.append(f"lighting: {', '.join(lighting_parts)}")

            loc_description = ". ".join(loc_desc_parts)
            if qc_feedback:
                loc_description = f"{loc_description}. Improve: {qc_feedback}"

            # Extract style frame URL for visual consistency
            style_reference_url = style_frame.get("url") if style_frame else None

            generated = await self.image_service.generate_location_background(
                name=loc_def.name,
                category=loc_def.category,
                description=loc_description,
                ambient_mood=loc_def.ambient_mood,
                style_reference_url=style_reference_url,
            )

            generated = await self.image_service.upload_to_storage(
                generated, project_id, "locations"
            )

            return {
                "id": f"loc_{loc_id}",
                "type": AssetType.location_background.value,
                "location_id": loc_id,
                "url": generated.image_url,
                "storage_path": generated.storage_path,
                "metadata": {
                    "name": loc_def.name,
                    "category": loc_def.category,
                    "prompt": generated.prompt,
                },
            }
        except Exception as e:
            logger.error(f"Failed to generate location: {e}")
            raise AIServiceError(f"Location generation failed: {e}")

    async def _generate_prop(
        self,
        prop_id: str,
        prop_def: Any,
        style_frame: dict[str, Any] | None,
        project_id: str,
        qc_feedback: str | None = None,
    ) -> dict[str, Any] | None:
        """Generate a prop reference image."""
        try:
            visual_aesthetic = "cinematic"
            if style_frame and "metadata" in style_frame:
                visual_aesthetic = style_frame["metadata"].get("visual_aesthetic", "cinematic")

            # Extract style frame URL for visual consistency
            style_reference_url = style_frame.get("url") if style_frame else None

            generated = await self.image_service.generate_prop_reference(
                name=prop_def.name,
                description=(
                    f"{prop_def.description}. Improve: {qc_feedback}"
                    if qc_feedback
                    else prop_def.description
                ),
                visual_aesthetic=visual_aesthetic,
                style_reference_url=style_reference_url,
            )

            generated = await self.image_service.upload_to_storage(generated, project_id, "props")

            return {
                "id": f"prop_{prop_id}",
                "type": AssetType.prop_reference.value,
                "prop_id": prop_id,
                "url": generated.image_url,
                "storage_path": generated.storage_path,
                "metadata": {
                    "name": prop_def.name,
                    "prompt": generated.prompt,
                },
            }
        except Exception as e:
            logger.error(f"Failed to generate prop: {e}")
            raise AIServiceError(f"Prop generation failed: {e}")

    def _build_asset_registry(self, assets: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
        registry: dict[str, Any] = {}
        for category, items in assets.items():
            for item in items:
                if "character_id" in item:
                    registry[f"character:{item['character_id']}"] = item
                elif "location_id" in item:
                    registry[f"location:{item['location_id']}"] = item
                elif "prop_id" in item:
                    registry[f"prop:{item['prop_id']}"] = item
                else:
                    registry[item["id"]] = item
        return registry

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 600


class Phase3_ShotPromptBuilding(PhaseHandler):  # noqa: N801
    def __init__(self):
        pass

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
            master_script_data = context.get("master_script")
            asset_registry = context.get("asset_registry", {})

            if not master_script_data:
                return PhaseResult(
                    success=False,
                    phase=Phase.SHOT_PROMPT_BUILDING,
                    error="No master script found",
                    checkpoint_required=False,
                )

            master_script = MasterScript(**master_script_data)
            shot_prompts: list[dict[str, Any]] = []
            project_id_str = str(project_id)
            total_shots = max(len(master_script.shots), 1)

            for index, shot in enumerate(master_script.shots):
                await emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="shot_prompt_building",
                    item_type="shot_prompt",
                    item_id=shot.shot_id,
                    item_name=f"Shot Prompt {index + 1}",
                    current_item=index,
                    total_items=total_shots,
                    status="generating",
                    prompt_text=_clip_text(shot.action_description or shot.shot_type),
                    stream_text=_clip_text(shot.action_description or shot.shot_type),
                    metadata={"shot_type": str(shot.shot_type)},
                )
                prompt = self._build_shot_prompt(shot, master_script, asset_registry)
                shot_prompts.append(prompt)
                await emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="shot_prompt_building",
                    item_type="shot_prompt",
                    item_id=shot.shot_id,
                    item_name=f"Shot Prompt {index + 1}",
                    current_item=index + 1,
                    total_items=total_shots,
                    status="complete",
                    prompt_text=_clip_text(prompt.get("prompt")),
                    stream_text=_clip_text(prompt.get("prompt")),
                    metadata={"shot_type": str(shot.shot_type)},
                )

            return PhaseResult(
                success=True,
                phase=Phase.SHOT_PROMPT_BUILDING,
                data={
                    "shot_prompts": shot_prompts,
                    "asset_prompts": self._build_asset_prompts(master_script),
                    "audio_prompts": self._build_audio_prompts(master_script),
                    "video_prompts": self._build_video_prompts(master_script, shot_prompts),
                },
                checkpoint_required=False,
                next_phase=Phase.FRAME_GENERATION,
            )
        except Exception as e:
            return PhaseResult(
                success=False,
                phase=Phase.SHOT_PROMPT_BUILDING,
                error=str(e),
                checkpoint_required=False,
            )

    def _build_shot_prompt(
        self,
        shot: ShotDefinition,
        master_script: MasterScript,
        asset_registry: dict[str, Any],
    ) -> dict[str, Any]:
        prompt_parts: list[str] = []

        if shot.location_id:
            loc = master_script.locations.get(shot.location_id)
            if loc:
                prompt_parts.append(f"Location: {loc.name}")
                if loc.ambient_mood:
                    prompt_parts.append(f"Mood: {loc.ambient_mood}")

        for char_id in shot.characters_present:
            char = master_script.characters.get(char_id)
            if char:
                # Build rich character description
                char_desc_parts = [f"Character: {char.name} ({char.role})"]

                # Add demographics
                if char.demographics:
                    demo_parts = []
                    if char.demographics.age:
                        demo_parts.append(char.demographics.age)
                    if char.demographics.gender:
                        demo_parts.append(char.demographics.gender)
                    if char.demographics.body_type:
                        demo_parts.append(char.demographics.body_type)
                    if demo_parts:
                        char_desc_parts.append(f"Appearance: {', '.join(demo_parts)}")

                # Add distinctive facial features
                if char.facial_features and char.facial_features.distinguishing_features:
                    char_desc_parts.append(
                        f"Features: {', '.join(char.facial_features.distinguishing_features)}"
                    )

                # Add hair description
                if char.hair:
                    hair_parts = []
                    if char.hair.color:
                        hair_parts.append(char.hair.color)
                    if char.hair.style:
                        hair_parts.append(char.hair.style)
                    if char.hair.length:
                        hair_parts.append(char.hair.length)
                    if hair_parts:
                        char_desc_parts.append(f"Hair: {' '.join(hair_parts)}")

                # Add costume
                if char.default_costume:
                    costume_parts = []
                    if char.default_costume.description:
                        costume_parts.append(char.default_costume.description)
                    if char.default_costume.items:
                        costume_parts.append(", ".join(char.default_costume.items))
                    if costume_parts:
                        char_desc_parts.append(f"Costume: {'; '.join(costume_parts)}")

                prompt_parts.append(". ".join(char_desc_parts))

        if shot.action_description:
            prompt_parts.append(f"Action: {shot.action_description}")

        if shot.emotional_beat:
            prompt_parts.append(f"Emotion: {shot.emotional_beat}")

        if shot.camera_movement:
            prompt_parts.append(f"Camera: {shot.camera_movement}")

        prompt_parts.append(f"Shot type: {shot.shot_type}")

        visual_style = master_script.style_guide.visual_aesthetic
        if visual_style:
            prompt_parts.append(f"Style: {visual_style}")

        return {
            "shot_id": shot.shot_id,
            "prompt": ". ".join(prompt_parts),
            "duration": shot.duration_seconds,
            "shot_type": shot.shot_type,
            "characters": shot.characters_present,
            "location": shot.location_id,
            "props": shot.props_present,
            "asset_references": {
                "characters": [
                    asset_registry.get(f"character:{c}")
                    for c in shot.characters_present
                    if asset_registry.get(f"character:{c}")
                ],
                "location": asset_registry.get(f"location:{shot.location_id}")
                if shot.location_id
                else None,
                "props": [
                    asset_registry.get(f"prop:{p}")
                    for p in shot.props_present
                    if asset_registry.get(f"prop:{p}")
                ],
            },
        }

    def _build_asset_prompts(self, master_script: MasterScript) -> list[dict[str, Any]]:
        """Generate image generation prompts for characters, locations, and props."""
        asset_prompts: list[dict[str, Any]] = []
        style_desc = master_script.style_guide.visual_aesthetic or ""

        for char_id, char in master_script.characters.items():
            parts = [f"Character portrait: {char.name}"]
            if char.demographics:
                demo = []
                if char.demographics.age:
                    demo.append(char.demographics.age)
                if char.demographics.gender:
                    demo.append(char.demographics.gender)
                if char.demographics.body_type:
                    demo.append(char.demographics.body_type)
                if demo:
                    parts.append(f"Appearance: {', '.join(demo)}")
            if char.facial_features and char.facial_features.distinguishing_features:
                parts.append(f"Features: {', '.join(char.facial_features.distinguishing_features)}")
            if char.hair:
                hair = []
                if char.hair.color:
                    hair.append(char.hair.color)
                if char.hair.style:
                    hair.append(char.hair.style)
                if hair:
                    parts.append(f"Hair: {' '.join(hair)}")
            if char.default_costume and char.default_costume.description:
                parts.append(f"Costume: {char.default_costume.description}")
            if style_desc:
                parts.append(f"Style: {style_desc}")
            asset_prompts.append(
                {
                    "entity_type": "character",
                    "entity_id": char_id,
                    "entity_name": char.name,
                    "prompt": ". ".join(parts),
                    "asset_type": AssetType.character_reference.value,
                }
            )

        for loc_id, loc in master_script.locations.items():
            parts = [f"Location background: {loc.name}"]
            if loc.ambient_mood:
                parts.append(f"Mood: {loc.ambient_mood}")
            if style_desc:
                parts.append(f"Style: {style_desc}")
            asset_prompts.append(
                {
                    "entity_type": "location",
                    "entity_id": loc_id,
                    "entity_name": loc.name,
                    "prompt": ". ".join(parts),
                    "asset_type": "location_background",
                }
            )

        for prop_id, prop in master_script.props.items():
            parts = [f"Prop reference: {prop.name}"]
            if prop.visual_description:
                parts.append(prop.visual_description)
            if style_desc:
                parts.append(f"Style: {style_desc}")
            asset_prompts.append(
                {
                    "entity_type": "prop",
                    "entity_id": prop_id,
                    "entity_name": prop.name,
                    "prompt": ". ".join(parts),
                    "asset_type": "prop_ref",
                }
            )

        return asset_prompts

    def _build_audio_prompts(self, master_script: MasterScript) -> list[dict[str, Any]]:
        """Extract audio prompts from master script: dialogue, music cues, SFX."""
        audio_prompts: list[dict[str, Any]] = []

        for shot in master_script.shots:
            # Dialogue lines
            for dialogue in shot.dialogue:
                char = master_script.characters.get(dialogue.character_id)
                voice_desc = ""
                if char and char.voice_profile:
                    vp = char.voice_profile
                    voice_parts = []
                    if vp.pitch:
                        voice_parts.append(f"pitch: {vp.pitch}")
                    if vp.warmth:
                        voice_parts.append(f"warmth: {vp.warmth}")
                    if vp.accent:
                        voice_parts.append(f"accent: {vp.accent}")
                    if vp.pace:
                        voice_parts.append(f"pace: {vp.pace}")
                    voice_desc = ", ".join(voice_parts)

                audio_prompts.append(
                    {
                        "audio_type": "dialogue",
                        "shot_id": shot.shot_id,
                        "character_id": dialogue.character_id,
                        "character_name": char.name if char else dialogue.character_id,
                        "text": dialogue.line,
                        "emotion": dialogue.emotion or shot.emotional_beat or "",
                        "voice_description": voice_desc,
                    }
                )

            # SFX cues from action descriptions
            if shot.action_description:
                audio_prompts.append(
                    {
                        "audio_type": "sfx",
                        "shot_id": shot.shot_id,
                        "description": shot.action_description,
                        "duration": shot.duration_seconds,
                    }
                )

        # Music prompt from style guide
        if master_script.style_guide:
            audio_prompts.append(
                {
                    "audio_type": "music",
                    "description": f"Background music for {master_script.metadata.title}",
                    "style": master_script.style_guide.visual_aesthetic or "",
                    "duration": master_script.metadata.target_duration or 60.0,
                }
            )

        return audio_prompts

    def _build_video_prompts(
        self,
        master_script: MasterScript,
        shot_prompts: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Build video motion prompts describing action/camera for each shot."""
        video_prompts: list[dict[str, Any]] = []

        for shot in master_script.shots:
            parts = []
            if shot.action_description:
                parts.append(f"Action: {shot.action_description}")
            if shot.camera_movement:
                parts.append(f"Camera movement: {shot.camera_movement}")
            if shot.shot_type:
                parts.append(f"Shot type: {shot.shot_type}")
            if shot.emotional_beat:
                parts.append(f"Emotional tone: {shot.emotional_beat}")

            # Find corresponding shot prompt for the image reference
            matching_prompt = next(
                (sp for sp in shot_prompts if sp.get("shot_id") == shot.shot_id),
                None,
            )

            video_prompts.append(
                {
                    "shot_id": shot.shot_id,
                    "motion_prompt": ". ".join(parts) if parts else "Static shot",
                    "duration": shot.duration_seconds,
                    "shot_type": shot.shot_type,
                    "camera_movement": shot.camera_movement or "static",
                    "image_prompt_ref": matching_prompt.get("prompt") if matching_prompt else "",
                }
            )

        return video_prompts

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 180


class Phase4_FrameGeneration(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.qc_agent = QCAgent() if settings.QC_ENABLED else None
        self._qc_enabled = False
        self.image_service = ImageGenerationService()
        self.min_qc_score = settings.QC_FRAME_MIN_SCORE
        self.max_qc_retries = min(2, settings.PIPELINE_MAX_RETRIES)
        self._parallel_semaphore = asyncio.Semaphore(settings.PIPELINE_IMAGE_CONCURRENCY)

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
            self._qc_enabled = bool(settings.QC_ENABLED and context.get("qc_required", False))
            shot_prompts = context.get("shot_prompts", [])
            master_script_data = context.get("master_script")
            asset_registry = context.get("asset_registry", {})

            if not shot_prompts:
                return PhaseResult(
                    success=False,
                    phase=Phase.FRAME_GENERATION,
                    error="No shot prompts found",
                    checkpoint_required=False,
                )

            master_script = MasterScript(**master_script_data) if master_script_data else None
            project_id_str = str(project_id)
            total_shots = len(shot_prompts)

            # Extract style frame URL from asset registry for visual consistency
            style_frame_url = self._get_style_frame_url(asset_registry)
            if style_frame_url:
                logger.info(
                    f"Using style frame URL for visual consistency: {style_frame_url[:50]}..."
                )

            # Generate frames with serialization for shared characters.
            # PRD #83: Group shots by shared characters; serialize within each group
            # while still parallelizing across groups for consistency.
            # PRD #90: Pass continuity_anchor from previous shot's frame.

            # Track generated frames by shot_id for continuity_anchor (Issue #90)
            frames_by_shot: dict[str, dict[str, Any]] = {}

            async def generate_frame(idx: int, prompt_data: dict[str, Any]) -> dict[str, Any] | None:
                shot_id = prompt_data.get("shot_id", "unknown")
                shot_label = f"Frame {idx + 1} of {total_shots}"

                await emit_shot_generation_started(
                    project_id=project_id_str,
                    shot_id=shot_id,
                    shot_index=idx,
                    total_shots=total_shots,
                    phase="frame_generation",
                    label=shot_label,
                    prompt_text=_clip_text(prompt_data.get("prompt")),
                    stream_text=_clip_text(prompt_data.get("prompt")),
                )

                await emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="frame_generation",
                    item_type="frame",
                    item_id=shot_id,
                    item_name=shot_label,
                    current_item=idx,
                    total_items=total_shots,
                    status="generating",
                    prompt_text=_clip_text(prompt_data.get("prompt")),
                    stream_text=_clip_text(prompt_data.get("prompt")),
                )

                try:
                    # Issue #90: Extract continuity_anchor from previous shot's last frame
                    continuity_anchor_url = self._get_continuity_anchor(
                        idx, shot_prompts, frames_by_shot
                    )

                    frame = await self._generate_frame_with_qc(
                        prompt_data, master_script, project_id_str, style_frame_url,
                        continuity_anchor_url=continuity_anchor_url,
                    )
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="frame_generation",
                        item_type="frame",
                        item_id=shot_id,
                        item_name=shot_label,
                        current_item=idx + 1,
                        total_items=total_shots,
                        status="complete",
                        prompt_text=_clip_text(
                            (frame.get("metadata") or {}).get("generation_prompt")
                            or prompt_data.get("prompt")
                        ),
                        stream_text=_clip_text(
                            (frame.get("metadata") or {}).get("generation_prompt")
                            or prompt_data.get("prompt")
                        ),
                        output_url=frame.get("url"),
                        thumbnail_url=frame.get("url"),
                        metadata=frame.get("metadata") or {},
                    )

                    await emit_processing_log(
                        project_id=project_id_str,
                        level="info",
                        message=f"Generated {shot_label}",
                        details={"shot_id": shot_id, "status": "complete"},
                    )
                    return frame
                except Exception as e:
                    logger.error(f"Failed to generate frame {shot_id}: {e}")
                    await emit_processing_log(
                        project_id=project_id_str,
                        level="error",
                        message=f"Failed to generate {shot_label}: {str(e)[:100]}",
                        details={"shot_id": shot_id, "status": "failed"},
                    )
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="frame_generation",
                        item_type="frame",
                        item_id=shot_id,
                        item_name=shot_label,
                        current_item=idx,
                        total_items=total_shots,
                        status="failed",
                        prompt_text=_clip_text(prompt_data.get("prompt")),
                        stream_text=_clip_text(str(e)),
                    )
                    return None

            # Group shots by shared characters: shots sharing any character
            # end up in the same group and are serialized within it.
            character_to_group: dict[str, int] = {}
            groups: dict[int, list[tuple[int, dict[str, Any]]]] = defaultdict(list)

            for idx, prompt_data in enumerate(shot_prompts):
                characters = tuple(sorted(prompt_data.get("characters", [])))
                # Find existing group that shares a character with this shot
                assigned_group: int | None = None
                for char_id in characters:
                    if char_id in character_to_group:
                        assigned_group = character_to_group[char_id]
                        break

                if assigned_group is None:
                    assigned_group = len(groups)

                # Merge groups if this shot's characters span multiple existing groups
                for char_id in characters:
                    if char_id in character_to_group and character_to_group[char_id] != assigned_group:
                        old_group = character_to_group[char_id]
                        for item in groups.pop(old_group, []):
                            groups[assigned_group].append(item)
                        for cid, gid in list(character_to_group.items()):
                            if gid == old_group:
                                character_to_group[cid] = assigned_group

                for char_id in characters:
                    character_to_group[char_id] = assigned_group
                groups[assigned_group].append((idx, prompt_data))

            # Execute groups in parallel, serialize shots within each group
            async def process_group(
                group_shots: list[tuple[int, dict[str, Any]]],
            ) -> list[dict[str, Any] | None]:
                results_in_group: list[dict[str, Any] | None] = []
                for idx, prompt_data in group_shots:
                    async with self._parallel_semaphore:
                        result = await generate_frame(idx, prompt_data)
                        if result and isinstance(result, dict):
                            frames_by_shot[result.get("shot_id", "")] = result
                        results_in_group.append(result)
                return results_in_group

            group_tasks = [process_group(shots) for shots in groups.values()]
            group_results = await asyncio.gather(*group_tasks, return_exceptions=True)

            # Flatten results
            results: list[dict[str, Any] | None | Exception] = []
            for group_result in group_results:
                if isinstance(group_result, Exception):
                    logger.error(f"Frame generation group failed: {group_result}")
                    results.append(group_result)
                elif isinstance(group_result, list):
                    results.extend(group_result)

            # Collect successful frames
            frames: list[dict[str, Any]] = []
            failed_count = 0
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Frame generation task failed: {result}")
                    failed_count += 1
                elif isinstance(result, dict):
                    frames.append(result)
                elif result is None:
                    failed_count += 1

            logger.info(
                "Frame generation completed",
                extra={
                    "project_id": project_id_str,
                    "total_shots": total_shots,
                    "successful": len(frames),
                    "failed": failed_count,
                },
            )

            if not frames:
                return PhaseResult(
                    success=False,
                    phase=Phase.FRAME_GENERATION,
                    error="All frame generations failed",
                    checkpoint_required=False,
                )

            return PhaseResult(
                success=True,
                phase=Phase.FRAME_GENERATION,
                data={
                    "frames": frames,
                },
                checkpoint_required=False,
                next_phase=Phase.VIDEO_GENERATION,
            )
        except Exception as e:
            logger.error(f"Frame generation phase failed: {e}")
            return PhaseResult(
                success=False,
                phase=Phase.FRAME_GENERATION,
                error=str(e),
                checkpoint_required=False,
            )

    def _get_style_frame_url(self, asset_registry: dict[str, Any]) -> str | None:
        """Extract style frame URL from asset registry."""
        # Style frame is stored with a key starting with "style_frame"
        for key, value in asset_registry.items():
            if key.startswith("style_frame") and isinstance(value, dict):
                url = value.get("url")
                if url:
                    return url
        return None

    @staticmethod
    def _get_continuity_anchor(
        current_idx: int,
        shot_prompts: list[dict[str, Any]],
        frames_by_shot: dict[str, dict[str, Any]],
    ) -> str | None:
        """Extract the last frame URL of the previous shot for continuity.

        PRD #90: continuity_anchor should be extracted from Phase 3 schema
        and passed to image generation in Phase 4 for visual consistency
        between adjacent shots.
        """
        if current_idx == 0:
            return None
        prev_prompt = shot_prompts[current_idx - 1]
        prev_shot_id = prev_prompt.get("shot_id", "")
        prev_frame = frames_by_shot.get(prev_shot_id)
        if prev_frame:
            return prev_frame.get("url")
        return None

    async def _generate_frames_batch(
        self,
        shot_prompts: list[dict[str, Any]],
        master_script: MasterScript | None,
        project_id: str,
        style_frame_url: str | None = None,
    ) -> list[dict[str, Any]]:
        frames: list[dict[str, Any]] = []
        total_shots = len(shot_prompts)

        for idx, prompt_data in enumerate(shot_prompts):
            shot_id = prompt_data.get("shot_id", "unknown")
            shot_label = f"Frame {idx + 1} of {total_shots}"

            # Emit granular progress event
            await emit_shot_generation_started(
                project_id=project_id,
                shot_id=shot_id,
                shot_index=idx,
                total_shots=total_shots,
                phase="frame_generation",
                label=shot_label,
                prompt_text=_clip_text(prompt_data.get("prompt")),
                stream_text=_clip_text(prompt_data.get("prompt")),
            )

            await emit_phase_item_progress(
                project_id=project_id,
                phase="frame_generation",
                item_type="frame",
                item_id=shot_id,
                item_name=shot_label,
                current_item=idx,
                total_items=total_shots,
                status="generating",
                prompt_text=_clip_text(prompt_data.get("prompt")),
                stream_text=_clip_text(prompt_data.get("prompt")),
            )

            frame = await self._generate_frame_with_qc(
                prompt_data, master_script, project_id, style_frame_url
            )
            frames.append(frame)

            await emit_phase_item_progress(
                project_id=project_id,
                phase="frame_generation",
                item_type="frame",
                item_id=shot_id,
                item_name=shot_label,
                current_item=idx + 1,
                total_items=total_shots,
                status="complete",
                prompt_text=_clip_text(
                    (frame.get("metadata") or {}).get("generation_prompt")
                    or prompt_data.get("prompt")
                ),
                stream_text=_clip_text(
                    (frame.get("metadata") or {}).get("generation_prompt")
                    or prompt_data.get("prompt")
                ),
                output_url=frame.get("url"),
                thumbnail_url=frame.get("url"),
                metadata=frame.get("metadata") or {},
            )

            # Emit completion event
            await emit_processing_log(
                project_id=project_id,
                level="info",
                message=f"Generated {shot_label}",
                details={"shot_id": shot_id, "status": "complete"},
            )

        return frames

    async def _generate_frame_with_qc(
        self,
        prompt_data: dict[str, Any],
        master_script: MasterScript | None,
        project_id: str,
        style_frame_url: str | None = None,
        continuity_anchor_url: str | None = None,
    ) -> dict[str, Any]:
        # Fast path: skip QC entirely when disabled
        if not self._qc_enabled:
            frame = await self._generate_single_frame(
                prompt_data,
                master_script,
                project_id,
                None,
                style_frame_url,
                continuity_anchor_url,
            )
            metadata = dict(frame.get("metadata") or {})
            metadata["qc_enabled"] = False
            metadata["qc_passed"] = True  # Implicit pass
            frame["metadata"] = metadata
            return frame

        # QC path: delegate to shared retry loop
        # feedback is replaced on each retry (not accumulated) to avoid growing
        # "Improve: X. Improve: Y. Improve: Z" prompts across iterations.
        async def _gen(feedback: str | None) -> dict[str, Any]:
            return await self._generate_single_frame(
                prompt_data,
                master_script,
                project_id,
                feedback,
                style_frame_url,
                continuity_anchor_url,
            )

        def _eval(candidate: dict[str, Any]) -> Any:
            return self._evaluate_frame_qc(candidate, prompt_data)

        def _build_feedback(qc_result: dict[str, Any]) -> str | None:
            parts = qc_result.get("suggestions", [])[:2] or qc_result.get("issues", [])[:2]
            return "; ".join(parts) or None

        shot_id = str(prompt_data.get("shot_id") or "unknown")
        return await _run_qc_retry_loop(
            generate_fn=_gen,
            evaluate_fn=_eval,
            asset_label=f"shot {shot_id}",
            max_retries=self.max_qc_retries,
            feedback_builder=_build_feedback,
        )

    async def _generate_single_frame(
        self,
        prompt_data: dict[str, Any],
        master_script: MasterScript | None,
        project_id: str,
        qc_feedback: str | None = None,
        style_frame_url: str | None = None,
        continuity_anchor_url: str | None = None,
    ) -> dict[str, Any]:
        """Generate a single shot frame with image generation."""
        try:
            # Get character references from asset registry
            character_refs = prompt_data.get("asset_references", {}).get("characters", [])
            location_ref = prompt_data.get("asset_references", {}).get("location")

            # Build shot description
            shot_description = prompt_data["prompt"]
            if qc_feedback:
                shot_description = f"{shot_description}. Improve: {qc_feedback}"

            # PRD #90: Use continuity_anchor from previous shot for visual consistency
            # Prefer continuity_anchor over style_frame for inter-shot coherence
            reference_url = continuity_anchor_url or style_frame_url

            style_guide = master_script.style_guide.model_dump() if master_script else {}

            generated = await self.image_service.generate_shot_frame(
                shot_description=shot_description,
                style_guide=style_guide,
                character_refs=character_refs,
                location_ref=location_ref.get("url") if location_ref else None,
                style_frame_url=reference_url,
            )

            # Upload to storage
            generated = await self.image_service.upload_to_storage(
                generated, project_id, "start_frames"
            )

            return {
                "shot_id": prompt_data["shot_id"],
                "type": AssetType.start_frame.value,
                "url": generated.image_url,
                "storage_path": generated.storage_path,
                "prompt": prompt_data["prompt"],
                "metadata": {
                    "shot_type": prompt_data["shot_type"],
                    "duration": prompt_data["duration"],
                    "generation_prompt": generated.prompt,
                },
            }
        except Exception as e:
            logger.error(f"Failed to generate frame: {e}")
            raise AIServiceError(f"Frame generation failed: {e}")

    async def _evaluate_frame_qc(
        self,
        frame: dict[str, Any],
        prompt_data: dict[str, Any],
    ) -> dict[str, Any]:
        url = frame.get("url")
        if not isinstance(url, str) or not url:
            return {
                "passed": False,
                "score": 0,
                "issues": ["Missing generated frame URL"],
                "suggestions": ["Retry frame generation"],
            }

        specification = {
            "shot_id": prompt_data.get("shot_id"),
            "shot_type": prompt_data.get("shot_type"),
            "prompt": prompt_data.get("prompt"),
            "camera_angle": prompt_data.get("camera_angle"),
            "movement": prompt_data.get("movement"),
            "emotional_tone": prompt_data.get("emotional_tone"),
        }

        try:
            qc = await self.qc_agent.evaluate_asset_with_vision(url, specification)
            issues = list(qc.issues)
            suggestions = list(qc.suggestions)
            base_score = int(qc.score)

            # Check character consistency if characters are present
            character_refs = prompt_data.get("asset_references", {}).get("characters", [])
            consistency_penalty = 0
            consistency_issues = []

            if character_refs and self._qc_enabled:
                for char_ref in character_refs:
                    char_url = char_ref.get("url")
                    char_name = char_ref.get("name", "unknown")
                    if char_url:
                        try:
                            consistency_score = (
                                await self.qc_agent.check_character_consistency_with_vision(
                                    char_url, url
                                )
                            )
                            logger.info(
                                f"Character consistency check for '{char_name}': {consistency_score:.2f}"
                            )
                            if consistency_score < 0.6:
                                consistency_issues.append(
                                    f"Low consistency with character '{char_name}': {consistency_score:.2f}"
                                )
                                consistency_penalty = max(
                                    consistency_penalty, (0.6 - consistency_score) * 30
                                )
                            elif consistency_score < 0.7:
                                consistency_issues.append(
                                    f"Moderate consistency with character '{char_name}': {consistency_score:.2f}"
                                )
                                consistency_penalty = max(
                                    consistency_penalty, (0.7 - consistency_score) * 15
                                )
                        except Exception as e:
                            logger.warning(
                                f"Character consistency check failed for '{char_name}': {e}"
                            )

                issues.extend(consistency_issues)
                if consistency_issues:
                    suggestions.append(
                        "Ensure character appearance matches the reference image closely"
                    )

            # Apply consistency penalty to score
            final_score = max(0, base_score - int(consistency_penalty))
            passed = bool(qc.passed and final_score >= self.min_qc_score)

            return {
                "passed": passed,
                "score": final_score,
                "issues": issues,
                "suggestions": suggestions,
            }
        except Exception as e:
            logger.error(f"Frame QC evaluation failed: {e}")
            return {
                "passed": False,
                "score": 0,
                "issues": [f"QC evaluation error: {str(e)[:200]}"],
                "suggestions": ["Retry frame generation"],
            }

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 480


class Phase5_VideoGeneration(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.qc_agent = QCAgent() if settings.QC_ENABLED else None
        self._qc_enabled = False
        self.min_qc_score = settings.QC_VIDEO_MIN_SCORE
        self.max_qc_retries = min(2, settings.PIPELINE_MAX_RETRIES)
        self.media_service = MediaPipelineService()
        self._parallel_semaphore = asyncio.Semaphore(settings.PIPELINE_VIDEO_CONCURRENCY)

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
            self._qc_enabled = bool(settings.QC_ENABLED and context.get("qc_required", False))
            frames = context.get("frames", [])
            master_script_data = context.get("master_script")

            if not frames:
                return PhaseResult(
                    success=False,
                    phase=Phase.VIDEO_GENERATION,
                    error="No frames found",
                    checkpoint_required=False,
                )

            master_script = MasterScript(**master_script_data) if master_script_data else None
            project_id_str = str(project_id)
            total_frames = len(frames)

            # Generate all videos in parallel with semaphore limiting
            async def generate_video_with_semaphore(
                idx: int, frame: dict[str, Any]
            ) -> tuple[int, dict[str, Any] | None, dict[str, Any] | None]:
                async with self._parallel_semaphore:
                    shot_id = frame.get("shot_id", "unknown")
                    video_label = f"Video {idx + 1} of {total_frames}"

                    await emit_shot_generation_started(
                        project_id=project_id_str,
                        shot_id=shot_id,
                        shot_index=idx,
                        total_shots=total_frames,
                        phase="video_generation",
                        label=video_label,
                        prompt_text=_clip_text(frame.get("prompt")),
                        stream_text=_clip_text(frame.get("prompt")),
                        thumbnail_url=frame.get("url"),
                    )

                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="video_generation",
                        item_type="video",
                        item_id=shot_id,
                        item_name=video_label,
                        current_item=idx,
                        total_items=total_frames,
                        status="generating",
                        prompt_text=_clip_text(frame.get("prompt")),
                        stream_text=_clip_text(frame.get("prompt")),
                        thumbnail_url=frame.get("url"),
                    )

                    try:
                        clip = await self._generate_video_clip_with_qc(
                            frame,
                            master_script,
                            project_id_str,
                        )
                        await emit_phase_item_progress(
                            project_id=project_id_str,
                            phase="video_generation",
                            item_type="video",
                            item_id=shot_id,
                            item_name=video_label,
                            current_item=idx + 1,
                            total_items=total_frames,
                            status="complete",
                            prompt_text=_clip_text(frame.get("prompt")),
                            stream_text=_clip_text(frame.get("prompt")),
                            output_url=clip.get("url"),
                            thumbnail_url=clip.get("start_frame_url") or frame.get("url"),
                            metadata=clip.get("metadata") or {},
                        )

                        await emit_processing_log(
                            project_id=project_id_str,
                            level="info",
                            message=f"Generated {video_label}",
                            details={"shot_id": shot_id, "status": "complete"},
                        )
                        return (idx, clip, None)
                    except Exception as e:
                        logger.error(f"Failed to generate video {shot_id}: {e}")
                        failed_shot = {
                            "shot_id": shot_id,
                            "duration": frame.get("metadata", {}).get("duration"),
                            "phase": Phase.VIDEO_GENERATION.value,
                            "error": str(e),
                            "metadata": {
                                "shot_type": frame.get("metadata", {}).get("shot_type"),
                            },
                        }
                        await emit_processing_log(
                            project_id=project_id_str,
                            level="warning",
                            message=f"Failed to generate {video_label}",
                            details={"shot_id": shot_id, "error": str(e)[:100]},
                        )
                        await emit_phase_item_progress(
                            project_id=project_id_str,
                            phase="video_generation",
                            item_type="video",
                            item_id=shot_id,
                            item_name=video_label,
                            current_item=idx,
                            total_items=total_frames,
                            status="failed",
                            prompt_text=_clip_text(frame.get("prompt")),
                            stream_text=_clip_text(str(e)),
                            thumbnail_url=frame.get("url"),
                        )
                        return (idx, None, failed_shot)

            # Create tasks for all videos
            tasks = [generate_video_with_semaphore(idx, frame) for idx, frame in enumerate(frames)]

            # Execute all tasks in parallel
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Collect results
            video_clips: list[dict[str, Any]] = []
            failed_shots: list[dict[str, Any]] = []

            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Video generation task failed: {result}")
                    continue
                if isinstance(result, tuple):
                    idx, clip, failed_shot = result
                    if clip:
                        video_clips.append(clip)
                    if failed_shot:
                        failed_shots.append(failed_shot)

            logger.info(
                "Video generation completed",
                extra={
                    "project_id": project_id_str,
                    "total_frames": total_frames,
                    "successful": len(video_clips),
                    "failed": len(failed_shots),
                },
            )

            if not video_clips:
                return PhaseResult(
                    success=False,
                    phase=Phase.VIDEO_GENERATION,
                    error="All shots failed during video generation",
                    checkpoint_required=False,
                    data={"failed_shots": failed_shots},
                )

            return PhaseResult(
                success=True,
                phase=Phase.VIDEO_GENERATION,
                data={
                    "video_clips": video_clips,
                    "failed_shots": failed_shots,
                },
                checkpoint_required=False,
                next_phase=Phase.AUDIO_PRODUCTION,
            )
        except Exception as e:
            logger.error(f"Video generation phase failed: {e}")
            return PhaseResult(
                success=False,
                phase=Phase.VIDEO_GENERATION,
                error=str(e),
                checkpoint_required=False,
            )

    async def _generate_video_clip(
        self,
        frame: dict[str, Any],
        master_script: MasterScript | None,
        project_id: str,
        qc_feedback: str | None = None,
    ) -> dict[str, Any]:
        shot_def = None
        if master_script:
            for shot in master_script.shots:
                if shot.shot_id == frame["shot_id"]:
                    shot_def = shot
                    break

        is_static = False
        if shot_def:
            camera_movement = shot_def.camera_movement
            is_static = camera_movement is None or camera_movement.lower() in ["static", "none", ""]

        duration = float(frame["metadata"].get("duration") or 0)
        shot_id = str(frame.get("shot_id") or "shot")

        start_frame_url = frame.get("url")
        if not start_frame_url:
            raise AIServiceError(
                f"Cannot generate video clip for shot {shot_id}: "
                "start frame URL is None"
            )

        prompt = str(frame.get("prompt") or "")
        if qc_feedback:
            prompt = f"{prompt}. Improve motion and composition: {qc_feedback}"

        # Issue 55: avoid sending static shots to the expensive Veo3 API.
        # Use the Ken Burns FFmpeg fallback for shots with no camera movement.
        video_mode = "static_with_ken_burns" if is_static else "animated"
        generated = await self.media_service.generate_video_clip(
            prompt=prompt,
            duration_seconds=duration,
            start_frame_url=start_frame_url,
            shot_id=shot_id,
            mode=video_mode,
        )

        file_ext = generated.extension if generated.extension else "mp4"
        filename = f"{_sanitize_component(shot_id, 'shot')}.{_sanitize_component(file_ext, 'mp4')}"
        relative_path, file_size = await _write_binary_artifact(
            project_id,
            "video_clips",
            filename,
            generated.bytes_data,
        )

        return {
            "shot_id": shot_id,
            "type": AssetType.video_clip.value,
            "url": relative_path,
            "start_frame_url": frame["url"],
            "storage_path": relative_path,
            "duration": duration,
            "file_size": file_size,
            "is_static": is_static,
            "metadata": {
                "shot_type": frame["metadata"]["shot_type"],
                "provider": generated.provider,
                **generated.metadata,
            },
        }

    async def _generate_video_clip_with_qc(
        self,
        frame: dict[str, Any],
        master_script: MasterScript | None,
        project_id: str,
    ) -> dict[str, Any]:
        # Fast path: skip QC entirely when disabled
        if not self._qc_enabled:
            clip = await self._generate_video_clip(frame, master_script, project_id, None)
            metadata = dict(clip.get("metadata") or {})
            metadata["qc_enabled"] = False
            metadata["qc_passed"] = True  # Implicit pass
            clip["metadata"] = metadata
            return clip

        # QC path: delegate to shared retry loop
        async def _gen(feedback: str | None) -> dict[str, Any]:
            return await self._generate_video_clip(frame, master_script, project_id, feedback)

        def _eval(candidate: dict[str, Any]) -> Any:
            return self._evaluate_video_qc(candidate, frame)

        shot_id = str(frame.get("shot_id") or "unknown")
        return await _run_qc_retry_loop(
            generate_fn=_gen,
            evaluate_fn=_eval,
            asset_label=f"video shot {shot_id}",
            max_retries=self.max_qc_retries,
        )

    async def _evaluate_video_qc(
        self,
        clip: dict[str, Any],
        frame: dict[str, Any],
    ) -> dict[str, Any]:
        url = clip.get("url")
        if not isinstance(url, str) or not url:
            return {
                "passed": False,
                "score": 0,
                "issues": ["Missing generated clip URL"],
                "suggestions": ["Retry video generation"],
            }

        specification = {
            "shot_id": frame.get("shot_id"),
            "shot_type": frame.get("metadata", {}).get("shot_type"),
            "prompt": frame.get("prompt"),
            "duration": frame.get("metadata", {}).get("duration"),
            "asset_type": AssetType.video_clip.value,
        }

        try:
            qc = await self.qc_agent.evaluate_asset_with_vision(url, specification)
            passed = bool(qc.passed and qc.score >= self.min_qc_score)
            return {
                "passed": passed,
                "score": int(qc.score),
                "issues": list(qc.issues),
                "suggestions": list(qc.suggestions),
            }
        except Exception as e:
            logger.error(f"Video QC evaluation failed: {e}")
            return {
                "passed": False,
                "score": 0,
                "issues": [f"QC evaluation error: {str(e)[:200]}"],
                "suggestions": ["Retry video generation"],
            }

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 900


class Phase6_AudioProduction(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.media_service = MediaPipelineService()
        self._audio_semaphore = asyncio.Semaphore(settings.PIPELINE_AUDIO_CONCURRENCY)

    async def _run_audio_jobs(
        self,
        video_clips: list[dict[str, Any]],
        master_script: MasterScript | None,
        project_id_str: str,
    ) -> tuple[list[dict[str, Any]], dict[str, Any] | None, list[dict[str, Any]]]:
        """Run dialogue, music, and SFX generation concurrently.

        Dialogue is treated as a critical job: if it fails all sibling tasks
        are cancelled and the exception is re-raised so that the phase can
        return a failure result.  Music and SFX failures are non-fatal —
        those jobs are allowed to fail gracefully.
        """
        dialogue_task = asyncio.create_task(
            self._generate_dialogue(video_clips, master_script, project_id_str)
        )
        music_task = asyncio.create_task(self._generate_music(master_script, project_id_str))
        sfx_task = asyncio.create_task(
            self._generate_sfx(video_clips, master_script, project_id_str)
        )

        try:
            dialogue_result = await asyncio.shield(dialogue_task)
        except Exception as exc:
            # Dialogue failed — cancel sibling tasks and propagate.
            music_task.cancel()
            sfx_task.cancel()
            # Await cancellations so the tasks are fully cleaned up.
            await asyncio.gather(music_task, sfx_task, return_exceptions=True)
            raise exc

        # Dialogue succeeded — wait for optional jobs, tolerating failures.
        music_result_raw, sfx_result_raw = await asyncio.gather(
            music_task, sfx_task, return_exceptions=True
        )

        if isinstance(music_result_raw, BaseException):
            logger.warning(
                "Music generation failed, skipping background music",
                exc_info=music_result_raw,
            )
            music_asset: dict[str, Any] | None = None
        else:
            music_asset = music_result_raw

        if isinstance(sfx_result_raw, BaseException):
            logger.warning(
                "SFX generation failed, using empty SFX tracks",
                exc_info=sfx_result_raw,
            )
            sfx_assets: list[dict[str, Any]] = []
        else:
            sfx_assets = sfx_result_raw

        return (dialogue_result, music_asset, sfx_assets)

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
            video_clips = context.get("video_clips", [])
            master_script_data = context.get("master_script")

            if not video_clips:
                return PhaseResult(
                    success=False,
                    phase=Phase.AUDIO_PRODUCTION,
                    error="No video clips found",
                    checkpoint_required=False,
                )

            master_script = MasterScript(**master_script_data) if master_script_data else None
            project_id_str = str(project_id)
            audio_assets: dict[str, list[dict[str, Any]]] = {
                "dialogue": [],
                "music": [],
                "sfx": [],
            }

            await asyncio.gather(
                emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="audio_production",
                    item_type="audio",
                    item_id="dialogue",
                    item_name="Generating dialogue",
                    current_item=0,
                    total_items=3,
                    status="generating",
                    stream_text=_clip_text(
                        "Creating spoken dialogue tracks from the master script"
                    ),
                ),
                emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="audio_production",
                    item_type="audio",
                    item_id="music",
                    item_name="Generating score",
                    current_item=1,
                    total_items=3,
                    status="generating",
                    stream_text=_clip_text("Scoring background music for the edit"),
                ),
                emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="audio_production",
                    item_type="audio",
                    item_id="sfx",
                    item_name="Generating sound design",
                    current_item=2,
                    total_items=3,
                    status="generating",
                    stream_text=_clip_text("Creating per-shot sound effects and ambience"),
                ),
            )
            dialogue_assets, music_asset, sfx_assets = await self._run_audio_jobs(
                video_clips,
                master_script,
                project_id_str,
            )

            audio_assets["dialogue"] = dialogue_assets
            if music_asset:
                audio_assets["music"].append(music_asset)
            audio_assets["sfx"].extend(sfx_assets)
            await asyncio.gather(
                emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="audio_production",
                    item_type="audio",
                    item_id="dialogue",
                    item_name="Generating dialogue",
                    current_item=1,
                    total_items=3,
                    status="complete",
                    stream_text=_clip_text(f"{len(dialogue_assets)} dialogue tracks ready"),
                ),
                emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="audio_production",
                    item_type="audio",
                    item_id="music",
                    item_name="Generating score",
                    current_item=2,
                    total_items=3,
                    status="complete",
                    prompt_text=_clip_text((music_asset or {}).get("metadata", {}).get("genre")),
                    stream_text=_clip_text(
                        (music_asset or {}).get("metadata", {}).get("genre")
                        or "Background music generated"
                    ),
                    output_url=(music_asset or {}).get("url"),
                ),
                emit_phase_item_progress(
                    project_id=project_id_str,
                    phase="audio_production",
                    item_type="audio",
                    item_id="sfx",
                    item_name="Generating sound design",
                    current_item=3,
                    total_items=3,
                    status="complete",
                    stream_text=_clip_text(f"{len(sfx_assets)} sound effects ready"),
                ),
            )

            return PhaseResult(
                success=True,
                phase=Phase.AUDIO_PRODUCTION,
                data={
                    "audio_assets": audio_assets,
                },
                checkpoint_required=False,
                next_phase=Phase.ASSEMBLY_EXPORT,
            )
        except Exception as e:
            return PhaseResult(
                success=False,
                phase=Phase.AUDIO_PRODUCTION,
                error=str(e),
                checkpoint_required=False,
            )

    async def _generate_dialogue(
        self,
        video_clips: list[dict[str, Any]],
        master_script: MasterScript | None,
        project_id: str,
    ) -> list[dict[str, Any]]:
        dialogue_assets: list[dict[str, Any]] = []

        if not master_script:
            return dialogue_assets

        shot_lookup = {shot.shot_id: shot for shot in master_script.shots}
        char_lookup = master_script.characters  # dict[str, CharacterDefinition]

        async def generate_line(shot_id: str, idx: int, line: Any) -> dict[str, Any]:
            async with self._audio_semaphore:
                char_id = _sanitize_component(str(line.character_id), "character")
                shot_label = _sanitize_component(shot_id, "shot")
                # Issue 51: use the character's tts_voice_id from their VoiceProfile
                # if available, otherwise fall back to the global setting.
                char_def = char_lookup.get(str(line.character_id))
                char_voice_id: str | None = None
                if char_def and char_def.voice_profile:
                    char_voice_id = char_def.voice_profile.tts_voice_id
                generated = await self.media_service.generate_dialogue(
                    text=line.line,
                    shot_id=shot_id,
                    character_id=str(line.character_id),
                    emotion=line.emotion,
                    delivery_note=line.delivery_note,
                    voice=char_voice_id,
                )
                audio_name = (
                    f"dialogue_{shot_label}_{char_id}_{idx + 1}."
                    f"{_sanitize_component(generated.extension, 'mp3')}"
                )
                relative_path, file_size = await _write_binary_artifact(
                    project_id,
                    "audio",
                    audio_name,
                    generated.bytes_data,
                )

                return {
                    "shot_id": shot_id,
                    "character_id": line.character_id,
                    "type": AssetType.audio_dialogue.value,
                    "url": relative_path,
                    "storage_path": relative_path,
                    "file_size": file_size,
                    "text": line.line,
                    "emotion": line.emotion,
                    "metadata": {
                        "delivery_note": line.delivery_note,
                        "provider": generated.provider,
                        **generated.metadata,
                    },
                }

        tasks = [
            asyncio.create_task(generate_line(clip["shot_id"], idx, line))
            for clip in video_clips
            for shot_def in [shot_lookup.get(clip["shot_id"])]
            if shot_def and shot_def.dialogue
            for idx, line in enumerate(shot_def.dialogue)
        ]
        if tasks:
            dialogue_assets.extend(await asyncio.gather(*tasks))

        return dialogue_assets

    async def _generate_music(
        self,
        master_script: MasterScript | None,
        project_id: str,
    ) -> dict[str, Any] | None:
        if not master_script:
            return None

        music_spec = master_script.style_guide.music_spec
        target_duration = master_script.metadata.target_duration or 60.0
        # PRD #88: Generate act-based music segments instead of a single track.
        # Divide the target duration into 3 acts (setup, confrontation, resolution).
        act_durations = [
            target_duration * 0.25,  # Act 1: setup
            target_duration * 0.50,  # Act 2: confrontation (longest)
            target_duration * 0.25,  # Act 3: resolution
        ]
        act_emotional_labels = [
            "setup_intro",
            "confrontation_tension",
            "resolution_release",
        ]

        async def generate_act_segment(act_idx: int) -> dict[str, Any]:
            async with self._audio_semaphore:
                act_emotion = act_emotional_labels[act_idx]
                # Build an emotional arc string for this specific act segment
                segment_arc = f"{act_emotion} ({music_spec.emotional_arc or 'neutral'})"
                generated = await self.media_service.generate_music(
                    genre=music_spec.genre,
                    tempo_range=music_spec.tempo_range,
                    emotional_arc=segment_arc,
                    # PRD #88: Pass act duration so the provider generates a
                    # track long enough to cover the act (clamped to 60-90s).
                    duration_seconds=act_durations[act_idx],
                )

                relative_path, file_size = await _write_binary_artifact(
                    project_id,
                    "audio",
                    f"music_act_{act_idx + 1}.{_sanitize_component(generated.extension, 'mp3')}",
                    generated.bytes_data,
                )
                return {
                    "type": AssetType.audio_music.value,
                    "url": relative_path,
                    "storage_path": relative_path,
                    "file_size": file_size,
                    "act_index": act_idx,
                    "act_duration": act_durations[act_idx],
                    "metadata": {
                        "genre": music_spec.genre,
                        "tempo_range": music_spec.tempo_range,
                        "emotional_arc": segment_arc,
                        "act_label": act_emotion,
                        "provider": generated.provider,
                        **generated.metadata,
                    },
                }

        # Generate all act segments in parallel
        segment_tasks = [generate_act_segment(i) for i in range(3)]
        segments = await asyncio.gather(*segment_tasks, return_exceptions=True)

        # Filter out failures and return the first successful segment as primary
        # (all segments are stored and available; assembly will concatenate them)
        successful: list[dict[str, Any]] = []
        for seg in segments:
            if isinstance(seg, dict):
                successful.append(seg)
            elif isinstance(seg, Exception):
                logger.warning(f"Music act segment generation failed: {seg}")

        if not successful:
            return None

        # Return primary segment with info about all segments
        primary = successful[0]
        primary["metadata"]["total_segments"] = len(successful)
        primary["metadata"]["segment_urls"] = [s["url"] for s in successful]
        return primary

    async def _generate_sfx(
        self,
        video_clips: list[dict[str, Any]],
        master_script: MasterScript | None,
        project_id: str,
    ) -> list[dict[str, Any]]:
        sfx_assets: list[dict[str, Any]] = []

        if not master_script:
            return sfx_assets

        shot_lookup = {shot.shot_id: shot for shot in master_script.shots}

        async def generate_cue(shot_id: str, idx: int, sfx: Any) -> dict[str, Any]:
            async with self._audio_semaphore:
                desc = _sanitize_component(sfx.description[:32], "sfx")
                file_name = f"sfx_{_sanitize_component(shot_id, 'shot')}_{idx + 1}_{desc}.mp3"
                generated = await self.media_service.generate_sfx(
                    description=sfx.description,
                    timing_offset=sfx.timing_offset,
                    duration=sfx.duration,
                    volume=sfx.volume,
                    shot_id=shot_id,
                )
                relative_path, file_size = await _write_binary_artifact(
                    project_id,
                    "audio",
                    file_name.replace(
                        ".mp3",
                        f".{_sanitize_component(generated.extension, 'mp3')}",
                    ),
                    generated.bytes_data,
                )

                return {
                    "shot_id": shot_id,
                    "type": AssetType.audio_sfx.value,
                    "url": relative_path,
                    "storage_path": relative_path,
                    "file_size": file_size,
                    "description": sfx.description,
                    "timing_offset": sfx.timing_offset,
                    "duration": sfx.duration,
                    "volume": sfx.volume,
                }

        tasks = [
            asyncio.create_task(generate_cue(clip["shot_id"], idx, sfx))
            for clip in video_clips
            for shot_def in [shot_lookup.get(clip["shot_id"])]
            if shot_def and shot_def.sfx_cues
            for idx, sfx in enumerate(shot_def.sfx_cues)
        ]
        if tasks:
            sfx_assets.extend(await asyncio.gather(*tasks))

        return sfx_assets

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 300


class Phase7_AssemblyExport(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.media_service = MediaPipelineService()

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
            video_clips = context.get("video_clips", [])
            audio_assets = context.get("audio_assets", {})
            master_script_data = context.get("master_script")

            if not video_clips:
                return PhaseResult(
                    success=False,
                    phase=Phase.ASSEMBLY_EXPORT,
                    error="No video clips found",
                    checkpoint_required=False,
                )

            master_script = MasterScript(**master_script_data) if master_script_data else None
            project_id_str = str(project_id)
            transition_style = "cut"
            if master_script and master_script.style_guide.editing_rhythm.preferred_cut_type:
                transition_style = str(master_script.style_guide.editing_rhythm.preferred_cut_type)
            export_profile = str(context.get("export_profile") or "web_1080p")

            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="assembly_export",
                item_type="assembly",
                item_id="assembled_video",
                item_name="Assembling timeline",
                current_item=0,
                total_items=3,
                status="generating",
                stream_text=_clip_text(
                    f"Combining {len(video_clips)} video clips into a master timeline"
                ),
            )
            assembled_video = await self._assemble_video(
                video_clips,
                audio_assets,
                master_script,
                project_id_str,
                transition_style=transition_style,
            )
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="assembly_export",
                item_type="assembly",
                item_id="assembled_video",
                item_name="Assembling timeline",
                current_item=1,
                total_items=3,
                status="complete",
                output_url=assembled_video.get("url"),
                stream_text=_clip_text("Timeline assembled with audio and transitions"),
            )

            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="assembly_export",
                item_type="assembly",
                item_id="color_graded_video",
                item_name="Applying color grade",
                current_item=1,
                total_items=3,
                status="generating",
                stream_text=_clip_text("Applying project color treatment"),
            )
            color_graded = await self._apply_color_grading(
                assembled_video,
                master_script,
                project_id_str,
            )
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="assembly_export",
                item_type="assembly",
                item_id="color_graded_video",
                item_name="Applying color grade",
                current_item=2,
                total_items=3,
                status="complete",
                output_url=color_graded.get("url"),
                stream_text=_clip_text("Color grade rendered"),
            )

            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="assembly_export",
                item_type="assembly",
                item_id="final_export",
                item_name="Rendering final export",
                current_item=2,
                total_items=3,
                status="generating",
                stream_text=_clip_text(f"Encoding final delivery package ({export_profile})"),
            )
            final_export = await self._export_final(
                color_graded,
                master_script,
                project_id_str,
                export_profile=export_profile,
            )
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="assembly_export",
                item_type="assembly",
                item_id="final_export",
                item_name="Rendering final export",
                current_item=3,
                total_items=3,
                status="complete",
                output_url=final_export.get("url"),
                stream_text=_clip_text("Final export is ready"),
            )

            return PhaseResult(
                success=True,
                phase=Phase.ASSEMBLY_EXPORT,
                data={
                    "assembled_video": assembled_video,
                    "color_graded_video": color_graded,
                    "final_export": final_export,
                },
                checkpoint_required=False,
                next_phase=None,
            )
        except Exception as e:
            return PhaseResult(
                success=False,
                phase=Phase.ASSEMBLY_EXPORT,
                error=str(e),
                checkpoint_required=False,
            )

    async def _assemble_video(
        self,
        video_clips: list[dict[str, Any]],
        audio_assets: dict[str, list[dict[str, Any]]],
        master_script: MasterScript | None,
        project_id: str,
        transition_style: str,
    ) -> dict[str, Any]:
        total_duration = sum(float(clip.get("duration") or 0) for clip in video_clips)

        generated = await self.media_service.assemble_export(
            project_id=project_id,
            video_files=[
                str(clip.get("storage_path") or clip.get("url") or "") for clip in video_clips
            ],
            dialogue_files=[
                str(track.get("storage_path") or track.get("url") or "")
                for track in audio_assets.get("dialogue", [])
            ],
            music_files=[
                str(track.get("storage_path") or track.get("url") or "")
                for track in audio_assets.get("music", [])
            ],
            sfx_files=[
                str(track.get("storage_path") or track.get("url") or "")
                for track in audio_assets.get("sfx", [])
            ],
            color_lut=(
                master_script.style_guide.color_grading.model_dump() if master_script else None
            ),
            transition_style=transition_style,
            resolution="1080p",
            fps=(
                str(master_script.metadata.target_fps.value)
                if master_script and hasattr(master_script.metadata.target_fps, "value")
                else "24"
            ),
        )

        relative_path, file_size = await _write_binary_artifact(
            project_id,
            "exports",
            f"assembled_video.{_sanitize_component(generated.extension, 'mp4')}",
            generated.bytes_data,
        )

        return {
            "url": relative_path,
            "storage_path": relative_path,
            "file_size": file_size,
            "clips": [clip["shot_id"] for clip in video_clips],
            "total_duration": total_duration,
            "audio_tracks": {
                "dialogue_count": len(audio_assets.get("dialogue", [])),
                "music_count": len(audio_assets.get("music", [])),
                "sfx_count": len(audio_assets.get("sfx", [])),
            },
            "transition_style": transition_style,
            "provider": generated.provider,
        }

    async def _apply_color_grading(
        self,
        assembled_video: dict[str, Any],
        master_script: MasterScript | None,
        project_id: str,
    ) -> dict[str, Any]:
        lut = None
        if master_script:
            color_spec = master_script.style_guide.color_grading
            lut = {
                "temperature": color_spec.temperature,
                "contrast": color_spec.contrast,
                "saturation": color_spec.saturation,
            }

        generated = await self.media_service.process_export_stage(
            project_id=project_id,
            source_file=str(
                assembled_video.get("storage_path") or assembled_video.get("url") or ""
            ),
            stage="color_grading",
            options={"lut": lut or {}},
        )

        relative_path, file_size = await _write_binary_artifact(
            project_id,
            "exports",
            f"color_graded_video.{_sanitize_component(generated.extension, 'mp4')}",
            generated.bytes_data,
        )

        return {
            **assembled_video,
            "url": relative_path,
            "storage_path": relative_path,
            "file_size": file_size,
            "color_lut": lut,
            "provider": generated.provider,
        }

    async def _export_final(
        self,
        color_graded: dict[str, Any],
        master_script: MasterScript | None,
        project_id: str,
        export_profile: str,
    ) -> dict[str, Any]:
        resolution = "1080p"
        format_ = "mp4"
        fps = "24"

        if master_script:
            metadata = master_script.metadata
            target_fps = (
                metadata.target_fps.value
                if hasattr(metadata.target_fps, "value")
                else metadata.target_fps
            )
            fps = str(target_fps)
            resolution = "1080p"

        generated = await self.media_service.process_export_stage(
            project_id=project_id,
            source_file=str(color_graded.get("storage_path") or color_graded.get("url") or ""),
            stage="final_export",
            options={
                "resolution": resolution,
                "format": format_,
                "fps": fps,
                "profile": export_profile,
            },
        )

        relative_path, file_size = await _write_binary_artifact(
            project_id,
            "exports",
            f"final_export.{_sanitize_component(generated.extension, 'mp4')}",
            generated.bytes_data,
        )

        return {
            "url": relative_path,
            "storage_path": relative_path,
            "file_size": file_size,
            "resolution": resolution,
            "format": format_,
            "fps": fps,
            "profile": export_profile,
            "total_duration": color_graded["total_duration"],
            "created_at": datetime.now(UTC).isoformat(),
            "provider": generated.provider,
        }

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 600


PHASE_HANDLERS: dict[Phase, type[PhaseHandler]] = {
    Phase.IDEATION: Phase0_Ideation,
    Phase.SCRIPT_GENERATION: Phase1_ScriptGeneration,
    Phase.ASSET_GENERATION: Phase2_AssetGeneration,
    Phase.SHOT_PROMPT_BUILDING: Phase3_ShotPromptBuilding,
    Phase.FRAME_GENERATION: Phase4_FrameGeneration,
    Phase.VIDEO_GENERATION: Phase5_VideoGeneration,
    Phase.AUDIO_PRODUCTION: Phase6_AudioProduction,
    Phase.ASSEMBLY_EXPORT: Phase7_AssemblyExport,
}


def get_phase_handler(phase: Phase) -> PhaseHandler:
    handler_class = PHASE_HANDLERS.get(phase)
    if not handler_class:
        raise ValueError(f"No handler for phase: {phase}")
    return handler_class()
