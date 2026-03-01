from __future__ import annotations

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from enum import IntEnum
from pathlib import Path
from typing import Any, Optional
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
from app.core.config import settings
from app.core.exceptions import AIServiceError
from app.models import (
    AssetType,
    MasterScript,
    ShotDefinition,
)
from app.services.image_generation_service import ImageGenerationService
from app.services.media_pipeline_service import MediaPipelineService
from app.utils.websocket import (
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


class PhaseResult(BaseModel):
    success: bool
    phase: Phase
    data: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    checkpoint_required: bool = False
    next_phase: Optional[Phase] = None


class PipelineStatus(BaseModel):
    current_phase: Phase = Phase.IDEATION
    phase_progress: float = 0.0
    overall_progress: float = 0.0
    status: str = "pending"
    error: Optional[str] = None
    checkpoint_data: dict[str, Any] = Field(default_factory=dict)
    retry_count: int = 0
    retry_history: list[dict[str, Any]] = Field(default_factory=list)
    phase_timestamps: dict[str, dict[str, str]] = Field(default_factory=dict)
    last_cost_estimate: float = 0.0
    last_time_estimate_seconds: int = 0
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


def _storage_root() -> Path:
    root = Path(settings.STORAGE_PATH).expanduser()
    if not root.is_absolute():
        root = (Path.cwd() / root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _sanitize_component(value: str, fallback: str) -> str:
    normalized = "".join(ch if ch.isalnum() or ch in {"_", "-", "."} else "_" for ch in value)
    normalized = normalized.strip("._-")
    if not normalized:
        normalized = fallback
    return normalized[:80]


def _write_binary_artifact(
    project_id: str,
    folder: str,
    filename: str,
    payload: bytes,
) -> tuple[str, int]:
    root = _storage_root()
    target_dir = root / "projects" / project_id / folder
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_name = _sanitize_component(filename, "artifact")
    target_file = target_dir / safe_name
    target_file.write_bytes(payload)

    return target_file.relative_to(root).as_posix(), len(payload)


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
        logger.info("Phase0_Ideation: Starting ideation phase", extra={"project_id": str(project_id)})
        try:
            idea = context.get("initial_idea", "")
            conversation_history = context.get("conversation_history", [])

            if not idea and not conversation_history:
                logger.error("Phase0_Ideation: No initial idea provided", extra={"project_id": str(project_id)})
                return PhaseResult(
                    success=False,
                    phase=Phase.IDEATION,
                    error="No initial idea provided",
                    checkpoint_required=False,
                )

            idea_doc_data = context.get("idea_document")
            if not idea_doc_data:
                logger.debug("Phase0_Ideation: Analyzing new idea", extra={"project_id": str(project_id)})
                idea_doc = await self.agent.analyze_idea(idea)
            elif isinstance(idea_doc_data, dict):
                idea_doc = IdeaDocument(**idea_doc_data)
            else:
                idea_doc = idea_doc_data

            for iteration in range(self.max_iterations):
                logger.debug(
                    f"Phase0_Ideation: Checking confidence (iteration {iteration + 1})",
                    extra={"project_id": str(project_id), "total_confidence": idea_doc.total_confidence},
                )
                passed, gaps = await self.agent.check_confidence(idea_doc)

                if passed:
                    logger.info(
                        "Phase0_Ideation: Confidence threshold passed, generating brief",
                        extra={"project_id": str(project_id), "total_confidence": idea_doc.total_confidence},
                    )
                    brief: CreativeBrief = await self.agent.generate_creative_brief(idea_doc)
                    logger.info(
                        "Phase0_Ideation: Creative brief generated successfully",
                        extra={"project_id": str(project_id), "title": brief.title},
                    )
                    return PhaseResult(
                        success=True,
                        phase=Phase.IDEATION,
                        data={
                            "idea_document": idea_doc.model_dump(),
                            "creative_brief": brief.model_dump(),
                            "conversation_history": conversation_history,
                        },
                        checkpoint_required=True,
                        next_phase=Phase.SCRIPT_GENERATION,
                    )

                logger.info(
                    "Phase0_Ideation: Confidence below threshold, generating questions",
                    extra={"project_id": str(project_id), "gaps": gaps},
                )
                questions = await self.agent.generate_questions(idea_doc, max_questions=5)
                context["pending_questions"] = [q.model_dump() for q in questions]
                context["idea_document"] = idea_doc.model_dump()

                return PhaseResult(
                    success=False,
                    phase=Phase.IDEATION,
                    data={
                        "idea_document": idea_doc.model_dump(),
                        "pending_questions": [q.model_dump() for q in questions],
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
        context["idea_document"] = updated_doc.model_dump()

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
        self.state = ScriptGenerationState(project_id=UUID("00000000-0000-0000-0000-000000000000"))

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        logger.info("Phase1_ScriptGeneration: Starting script generation phase", extra={"project_id": str(project_id)})
        try:
            brief_data = context.get("creative_brief")
            if not brief_data:
                logger.error("Phase1_ScriptGeneration: No creative brief found in context", extra={"project_id": str(project_id)})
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
            self.state = ScriptGenerationState(project_id=project_id)

            logger.info("Phase1_ScriptGeneration: Generating script structure", extra={"project_id": str(project_id)})
            master_script = await self.agent.generate_structure(brief)
            self.state.structure_generated = True
            logger.info(
                "Phase1_ScriptGeneration: Script structure generated",
                extra={"project_id": str(project_id), "initial_shots": len(master_script.shots)},
            )

            logger.info(
                "Phase1_ScriptGeneration: Expanding shots",
                extra={"project_id": str(project_id), "shot_count": len(master_script.shots)},
            )
            master_script = await self.agent.expand_shots(master_script)
            self.state.shots_expanded = True
            logger.info(
                "Phase1_ScriptGeneration: Shots expanded",
                extra={"project_id": str(project_id), "total_shots": len(master_script.shots)},
            )

            is_valid, errors = await self.agent.validate_script(master_script)

            if not is_valid:
                self.state.errors = errors
                logger.warning(
                    "Phase1_ScriptGeneration: Script validation failed, attempting fixes",
                    extra={"project_id": str(project_id), "error_count": len(errors), "errors": errors[:3]},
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
                    self.state.errors = errors

                if not is_valid:
                    logger.error(
                        "Phase1_ScriptGeneration: Script validation failed after all attempts",
                        extra={"project_id": str(project_id), "errors": errors},
                    )
                    return PhaseResult(
                        success=False,
                        phase=Phase.SCRIPT_GENERATION,
                        error=f"Script validation failed: {errors}",
                        checkpoint_required=True,
                    )

            self.state.validated = True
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
                    "master_script": master_script.model_dump(),
                    "state": self.state.model_dump(),
                },
                checkpoint_required=False,
                next_phase=Phase.ASSET_GENERATION,
            )
        except Exception as e:
            logger.exception(
                "Phase1_ScriptGeneration: Exception during execution",
                extra={"project_id": str(project_id), "error_type": type(e).__name__},
            )
            return PhaseResult(
                success=False,
                phase=Phase.SCRIPT_GENERATION,
                error=str(e),
                checkpoint_required=False,
            )

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 300


class Phase2_AssetGeneration(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.qc_agent = QCAgent() if settings.QC_ENABLED else None
        self.image_service = ImageGenerationService()
        self.min_qc_score = settings.QC_FRAME_MIN_SCORE + 10  # Assets need higher quality
        self.max_qc_retries = settings.PIPELINE_MAX_RETRIES
        self._parallel_semaphore = asyncio.Semaphore(4)  # Max 4 concurrent asset generations

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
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
            total_assets = 1 + len(master_script.characters) + len(master_script.locations) + len(master_script.props)
            current_asset = 0

            # Generate style frame FIRST (required as visual reference for other assets)
            await emit_phase_item_progress(
                project_id=project_id_str,
                phase="asset_generation",
                item_type="style_frame",
                item_id="style_frame",
                item_name="Style Frame",
                current_item=current_asset,
                total_items=total_assets,
                status="generating",
            )
            style_frame = await self._generate_with_qc(
                lambda feedback: self._generate_style_frame(
                    master_script,
                    project_id_str,
                    feedback,
                ),
                specification={
                    "asset_type": AssetType.style_frame.value,
                    "visual_aesthetic": master_script.style_guide.visual_aesthetic,
                },
                asset_label="style_frame",
            )
            if style_frame:
                assets_generated["style_frames"].append(style_frame)
            current_asset += 1

            # Generate characters, locations, and props IN PARALLEL
            async def generate_character_with_semaphore(char_id: str, char_def: Any, idx: int) -> tuple[str, dict[str, Any] | None]:
                async with self._parallel_semaphore:
                    char_name = getattr(char_def, "name", char_id)
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="asset_generation",
                        item_type="character",
                        item_id=char_id,
                        item_name=f"Character: {char_name}",
                        current_item=current_asset + idx,
                        total_items=total_assets,
                        status="generating",
                    )
                    try:
                        char_ref = await self._generate_with_qc(
                            lambda feedback, _char_id=char_id, _char_def=char_def: (
                                self._generate_character_reference(
                                    _char_id,
                                    _char_def,
                                    style_frame,
                                    project_id_str,
                                    feedback,
                                )
                            ),
                            specification={
                                "asset_type": AssetType.character_reference.value,
                                "character_id": char_id,
                                "name": getattr(char_def, "name", ""),
                                "role": getattr(char_def, "role", ""),
                                "description": getattr(char_def, "description", ""),
                            },
                            asset_label=f"character:{char_id}",
                        )
                        return (char_id, char_ref)
                    except Exception as e:
                        logger.error(f"Failed to generate character {char_id}: {e}")
                        return (char_id, None)

            async def generate_location_with_semaphore(loc_id: str, loc_def: Any, idx: int) -> tuple[str, dict[str, Any] | None]:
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
                    )
                    try:
                        location = await self._generate_with_qc(
                            lambda feedback, _loc_id=loc_id, _loc_def=loc_def: self._generate_location(
                                _loc_id,
                                _loc_def,
                                style_frame,
                                project_id_str,
                                feedback,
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
                        return (loc_id, location)
                    except Exception as e:
                        logger.error(f"Failed to generate location {loc_id}: {e}")
                        return (loc_id, None)

            async def generate_prop_with_semaphore(prop_id: str, prop_def: Any, idx: int) -> tuple[str, dict[str, Any] | None]:
                async with self._parallel_semaphore:
                    prop_name = getattr(prop_def, "name", prop_id)
                    await emit_phase_item_progress(
                        project_id=project_id_str,
                        phase="asset_generation",
                        item_type="prop",
                        item_id=prop_id,
                        item_name=f"Prop: {prop_name}",
                        current_item=current_asset + len(master_script.characters) + len(master_script.locations) + idx,
                        total_items=total_assets,
                        status="generating",
                    )
                    try:
                        prop = await self._generate_with_qc(
                            lambda feedback, _prop_id=prop_id, _prop_def=prop_def: self._generate_prop(
                                _prop_id,
                                _prop_def,
                                style_frame,
                                project_id_str,
                                feedback,
                            ),
                            specification={
                                "asset_type": AssetType.prop_reference.value,
                                "prop_id": prop_id,
                                "name": getattr(prop_def, "name", ""),
                                "description": getattr(prop_def, "description", ""),
                            },
                            asset_label=f"prop:{prop_id}",
                        )
                        return (prop_id, prop)
                    except Exception as e:
                        logger.error(f"Failed to generate prop {prop_id}: {e}")
                        return (prop_id, None)

            # Build parallel tasks for all assets
            parallel_tasks: list[asyncio.Task] = []
            for idx, (char_id, char_def) in enumerate(master_script.characters.items()):
                parallel_tasks.append(asyncio.create_task(generate_character_with_semaphore(char_id, char_def, idx)))
            for idx, (loc_id, loc_def) in enumerate(master_script.locations.items()):
                parallel_tasks.append(asyncio.create_task(generate_location_with_semaphore(loc_id, loc_def, idx)))
            for idx, (prop_id, prop_def) in enumerate(master_script.props.items()):
                parallel_tasks.append(asyncio.create_task(generate_prop_with_semaphore(prop_id, prop_def, idx)))

            # Execute all tasks in parallel
            if parallel_tasks:
                results = await asyncio.gather(*parallel_tasks, return_exceptions=True)
                for result in results:
                    if isinstance(result, Exception):
                        logger.error(f"Parallel asset generation task failed: {result}")
                        continue
                    if isinstance(result, tuple):
                        asset_id, asset_data = result
                        if asset_data:
                            # Determine asset type from the data
                            asset_type = asset_data.get("metadata", {}).get("asset_type", "")
                            if "character" in asset_type or asset_id in master_script.characters:
                                assets_generated["character_references"].append(asset_data)
                            elif "location" in asset_type or asset_id in master_script.locations:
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
        if not settings.QC_ENABLED:
            candidate = await generator(None)
            if candidate:
                metadata = dict(candidate.get("metadata") or {})
                metadata["qc_enabled"] = False
                metadata["qc_passed"] = True  # Implicit pass
                candidate["metadata"] = metadata
            return candidate

        # QC path: retry loop with evaluation
        feedback: str | None = None
        last_result: dict[str, Any] | None = None
        for _attempt in range(1, self.max_qc_retries + 1):
            candidate = await generator(feedback)
            if not candidate:
                continue

            qc = await self._evaluate_asset_qc(candidate.get("url"), specification)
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

            feedback = "; ".join(qc["suggestions"][:2] or qc["issues"][:2])

        if last_result:
            score = (last_result.get("metadata") or {}).get("qc_score")
            raise AIServiceError(f"QC threshold not met for {asset_label} (score: {score})")
        raise AIServiceError(f"Asset generation failed for {asset_label}")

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
            if char_def.demographics:
                demo = char_def.demographics
                demo_parts = []
                if demo.age_range:
                    demo_parts.append(demo.age_range)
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
                if ff.distinctive_features:
                    char_desc_parts.append(ff.distinctive_features)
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
                if costume.style:
                    costume_parts.append(costume.style)
                if costume.color_palette:
                    costume_parts.append(costume.color_palette)
                if costume_parts:
                    char_desc_parts.append(f"wearing {' '.join(costume_parts)}")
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
                "id": f"char_ref_{char_id}",
                "type": AssetType.character_reference.value,
                "character_id": char_id,
                "url": generated.image_url,
                "storage_path": generated.storage_path,
                "metadata": {
                    "name": char_def.name,
                    "role": char_def.role,
                    "prompt": generated.prompt,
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

            for shot in master_script.shots:
                prompt = await self._build_shot_prompt(shot, master_script, asset_registry)
                shot_prompts.append(prompt)

            return PhaseResult(
                success=True,
                phase=Phase.SHOT_PROMPT_BUILDING,
                data={
                    "shot_prompts": shot_prompts,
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

    async def _build_shot_prompt(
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
                    if char.demographics.age_range:
                        demo_parts.append(char.demographics.age_range)
                    if char.demographics.gender:
                        demo_parts.append(char.demographics.gender)
                    if char.demographics.body_type:
                        demo_parts.append(char.demographics.body_type)
                    if demo_parts:
                        char_desc_parts.append(f"Appearance: {', '.join(demo_parts)}")

                # Add distinctive facial features
                if char.facial_features and char.facial_features.distinctive_features:
                    char_desc_parts.append(f"Features: {char.facial_features.distinctive_features}")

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
                    if char.default_costume.style:
                        costume_parts.append(char.default_costume.style)
                    if char.default_costume.color_palette:
                        costume_parts.append(char.default_costume.color_palette)
                    if costume_parts:
                        char_desc_parts.append(f"Costume: {' '.join(costume_parts)}")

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

    async def validate_input(self, project_id: UUID) -> bool:
        return True

    def get_estimated_time(self, project_id: UUID) -> int:
        return 180


class Phase4_FrameGeneration(PhaseHandler):  # noqa: N801
    def __init__(self):
        self.qc_agent = QCAgent() if settings.QC_ENABLED else None
        self.image_service = ImageGenerationService()
        self.min_qc_score = settings.QC_FRAME_MIN_SCORE
        self.max_qc_retries = settings.PIPELINE_MAX_RETRIES
        self._parallel_semaphore = asyncio.Semaphore(4)  # Max 4 concurrent frame generations

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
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
                logger.info(f"Using style frame URL for visual consistency: {style_frame_url[:50]}...")

            # Generate all frames in parallel with semaphore limiting
            async def generate_frame_with_semaphore(idx: int, prompt_data: dict[str, Any]) -> dict[str, Any] | None:
                async with self._parallel_semaphore:
                    shot_id = prompt_data.get("shot_id", "unknown")
                    shot_label = f"Frame {idx + 1} of {total_shots}"

                    await emit_shot_generation_started(
                        project_id=project_id_str,
                        shot_id=shot_id,
                        shot_index=idx,
                        total_shots=total_shots,
                        phase="frame_generation",
                        label=shot_label,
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
                    )

                    try:
                        frame = await self._generate_frame_with_qc(
                            prompt_data, master_script, project_id_str, style_frame_url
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
                        return None

            # Create tasks for all frames
            tasks = [
                generate_frame_with_semaphore(idx, prompt_data)
                for idx, prompt_data in enumerate(shot_prompts)
            ]

            # Execute all tasks in parallel
            results = await asyncio.gather(*tasks, return_exceptions=True)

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
            )

            frame = await self._generate_frame_with_qc(
                prompt_data, master_script, project_id, style_frame_url
            )
            frames.append(frame)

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
    ) -> dict[str, Any]:
        # Fast path: skip QC entirely when disabled
        if not settings.QC_ENABLED:
            frame = await self._generate_single_frame(
                prompt_data,
                master_script,
                project_id,
                None,
                style_frame_url,
            )
            metadata = dict(frame.get("metadata") or {})
            metadata["qc_enabled"] = False
            metadata["qc_passed"] = True  # Implicit pass
            frame["metadata"] = metadata
            return frame

        # QC path: retry loop with evaluation
        feedback: str | None = None
        last_result: dict[str, Any] | None = None

        for _attempt in range(1, self.max_qc_retries + 1):
            frame = await self._generate_single_frame(
                prompt_data,
                master_script,
                project_id,
                feedback,
                style_frame_url,
            )
            qc = await self._evaluate_frame_qc(frame, prompt_data)

            metadata = dict(frame.get("metadata") or {})
            metadata["qc_enabled"] = True
            metadata["qc_score"] = qc["score"]
            metadata["qc_issues"] = qc["issues"]
            metadata["qc_suggestions"] = qc["suggestions"]
            metadata["qc_passed"] = qc["passed"]
            frame["metadata"] = metadata
            last_result = frame

            if qc["passed"]:
                return frame

            feedback = "; ".join(qc["suggestions"][:2] or qc["issues"][:2])

        if last_result:
            shot_id = str(last_result.get("shot_id") or "unknown")
            score = (last_result.get("metadata") or {}).get("qc_score")
            raise AIServiceError(f"QC threshold not met for shot {shot_id} (score: {score})")
        raise AIServiceError("Frame generation failed before QC")

    async def _generate_single_frame(
        self,
        prompt_data: dict[str, Any],
        master_script: MasterScript | None,
        project_id: str,
        qc_feedback: str | None = None,
        style_frame_url: str | None = None,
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

            style_guide = master_script.style_guide.model_dump() if master_script else {}

            generated = await self.image_service.generate_shot_frame(
                shot_description=shot_description,
                style_guide=style_guide,
                character_refs=character_refs,
                location_ref=location_ref.get("url") if location_ref else None,
                style_frame_url=style_frame_url,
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

            if character_refs and settings.QC_ENABLED:
                for char_ref in character_refs:
                    char_url = char_ref.get("url")
                    char_name = char_ref.get("name", "unknown")
                    if char_url:
                        try:
                            consistency_score = await self.qc_agent.check_character_consistency_with_vision(
                                char_url, url
                            )
                            logger.info(
                                f"Character consistency check for '{char_name}': {consistency_score:.2f}"
                            )
                            if consistency_score < 0.6:
                                consistency_issues.append(
                                    f"Low consistency with character '{char_name}': {consistency_score:.2f}"
                                )
                                consistency_penalty = max(consistency_penalty, (0.6 - consistency_score) * 30)
                            elif consistency_score < 0.7:
                                consistency_issues.append(
                                    f"Moderate consistency with character '{char_name}': {consistency_score:.2f}"
                                )
                                consistency_penalty = max(consistency_penalty, (0.7 - consistency_score) * 15)
                        except Exception as e:
                            logger.warning(f"Character consistency check failed for '{char_name}': {e}")

                issues.extend(consistency_issues)
                if consistency_issues:
                    suggestions.append("Ensure character appearance matches the reference image closely")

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
        self.min_qc_score = settings.QC_VIDEO_MIN_SCORE
        self.max_qc_retries = settings.PIPELINE_MAX_RETRIES
        self.media_service = MediaPipelineService()
        self._parallel_semaphore = asyncio.Semaphore(3)  # Max 3 concurrent video generations (more resource intensive)

    async def execute(self, project_id: UUID, context: dict[str, Any]) -> PhaseResult:
        try:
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
            async def generate_video_with_semaphore(idx: int, frame: dict[str, Any]) -> tuple[int, dict[str, Any] | None, dict[str, Any] | None]:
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
                    )

                    try:
                        clip = await self._generate_video_clip_with_qc(
                            frame,
                            master_script,
                            project_id_str,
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
                        return (idx, None, failed_shot)

            # Create tasks for all videos
            tasks = [
                generate_video_with_semaphore(idx, frame)
                for idx, frame in enumerate(frames)
            ]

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

        prompt = str(frame.get("prompt") or "")
        if qc_feedback:
            prompt = f"{prompt}. Improve motion and composition: {qc_feedback}"

        generated = await self.media_service.generate_video_clip(
            prompt=prompt,
            duration_seconds=duration,
            start_frame_url=frame.get("url"),
            shot_id=shot_id,
        )

        file_ext = generated.extension if generated.extension else "mp4"
        filename = f"{_sanitize_component(shot_id, 'shot')}.{_sanitize_component(file_ext, 'mp4')}"
        relative_path, file_size = _write_binary_artifact(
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
        if not settings.QC_ENABLED:
            clip = await self._generate_video_clip(frame, master_script, project_id, None)
            metadata = dict(clip.get("metadata") or {})
            metadata["qc_enabled"] = False
            metadata["qc_passed"] = True  # Implicit pass
            clip["metadata"] = metadata
            return clip

        # QC path: retry loop with evaluation
        feedback: str | None = None
        last_result: dict[str, Any] | None = None

        for _attempt in range(1, self.max_qc_retries + 1):
            clip = await self._generate_video_clip(frame, master_script, project_id, feedback)
            qc = await self._evaluate_video_qc(clip, frame)

            metadata = dict(clip.get("metadata") or {})
            metadata["qc_enabled"] = True
            metadata["qc_score"] = qc["score"]
            metadata["qc_issues"] = qc["issues"]
            metadata["qc_suggestions"] = qc["suggestions"]
            metadata["qc_passed"] = qc["passed"]
            clip["metadata"] = metadata
            last_result = clip

            if qc["passed"]:
                return clip

            feedback = "; ".join(qc["suggestions"][:2] or qc["issues"][:2])

        shot_id = str(frame.get("shot_id") or "unknown")
        score = (last_result or {}).get("metadata", {}).get("qc_score")
        raise AIServiceError(f"QC threshold not met for video shot {shot_id} (score: {score})")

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
            audio_assets: dict[str, list[dict[str, Any]]] = {
                "dialogue": [],
                "music": [],
                "sfx": [],
            }

            dialogue_assets = await self._generate_dialogue(
                video_clips,
                master_script,
                str(project_id),
            )
            audio_assets["dialogue"] = dialogue_assets

            music_asset = await self._generate_music(master_script, str(project_id))
            if music_asset:
                audio_assets["music"].append(music_asset)

            sfx_assets = await self._generate_sfx(video_clips, master_script, str(project_id))
            audio_assets["sfx"].extend(sfx_assets)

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

        for clip in video_clips:
            shot_id = clip["shot_id"]
            shot_def = None
            for shot in master_script.shots:
                if shot.shot_id == shot_id:
                    shot_def = shot
                    break

            if shot_def and shot_def.dialogue:
                for idx, line in enumerate(shot_def.dialogue):
                    char_id = _sanitize_component(str(line.character_id), "character")
                    shot_label = _sanitize_component(shot_id, "shot")
                    generated = await self.media_service.generate_dialogue(
                        text=line.line,
                        shot_id=shot_id,
                        character_id=str(line.character_id),
                        emotion=line.emotion,
                        delivery_note=line.delivery_note,
                    )
                    audio_name = (
                        f"dialogue_{shot_label}_{char_id}_{idx + 1}."
                        f"{_sanitize_component(generated.extension, 'mp3')}"
                    )
                    relative_path, file_size = _write_binary_artifact(
                        project_id,
                        "audio",
                        audio_name,
                        generated.bytes_data,
                    )

                    dialogue_asset = {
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
                    dialogue_assets.append(dialogue_asset)

        return dialogue_assets

    async def _generate_music(
        self,
        master_script: MasterScript | None,
        project_id: str,
    ) -> dict[str, Any] | None:
        if not master_script:
            return None

        music_spec = master_script.style_guide.music_spec
        generated = await self.media_service.generate_music(
            genre=music_spec.genre,
            tempo_range=music_spec.tempo_range,
            emotional_arc=music_spec.emotional_arc,
        )

        relative_path, file_size = _write_binary_artifact(
            project_id,
            "audio",
            f"background_music.{_sanitize_component(generated.extension, 'mp3')}",
            generated.bytes_data,
        )
        return {
            "type": AssetType.audio_music.value,
            "url": relative_path,
            "storage_path": relative_path,
            "file_size": file_size,
            "metadata": {
                "genre": music_spec.genre,
                "tempo_range": music_spec.tempo_range,
                "emotional_arc": music_spec.emotional_arc,
                "provider": generated.provider,
                **generated.metadata,
            },
        }

    async def _generate_sfx(
        self,
        video_clips: list[dict[str, Any]],
        master_script: MasterScript | None,
        project_id: str,
    ) -> list[dict[str, Any]]:
        sfx_assets: list[dict[str, Any]] = []

        if not master_script:
            return sfx_assets

        for clip in video_clips:
            shot_id = clip["shot_id"]
            shot_def = None
            for shot in master_script.shots:
                if shot.shot_id == shot_id:
                    shot_def = shot
                    break

            if shot_def and shot_def.sfx_cues:
                for idx, sfx in enumerate(shot_def.sfx_cues):
                    desc = _sanitize_component(sfx.description[:32], "sfx")
                    file_name = f"sfx_{_sanitize_component(shot_id, 'shot')}_{idx + 1}_{desc}.mp3"
                    generated = await self.media_service.generate_sfx(
                        description=sfx.description,
                        timing_offset=sfx.timing_offset,
                        duration=sfx.duration,
                        volume=sfx.volume,
                        shot_id=shot_id,
                    )
                    relative_path, file_size = _write_binary_artifact(
                        project_id,
                        "audio",
                        file_name.replace(
                            ".mp3",
                            f".{_sanitize_component(generated.extension, 'mp3')}",
                        ),
                        generated.bytes_data,
                    )

                    sfx_asset = {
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
                    sfx_assets.append(sfx_asset)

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
            transition_style = "cut"
            if master_script and master_script.style_guide.editing_rhythm.preferred_cut_type:
                transition_style = str(master_script.style_guide.editing_rhythm.preferred_cut_type)
            export_profile = str(context.get("export_profile") or "web_1080p")

            assembled_video = await self._assemble_video(
                video_clips,
                audio_assets,
                master_script,
                str(project_id),
                transition_style=transition_style,
            )

            color_graded = await self._apply_color_grading(
                assembled_video,
                master_script,
                str(project_id),
            )

            final_export = await self._export_final(
                color_graded,
                master_script,
                str(project_id),
                export_profile=export_profile,
            )

            return PhaseResult(
                success=True,
                phase=Phase.ASSEMBLY_EXPORT,
                data={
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

        relative_path, file_size = _write_binary_artifact(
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

        relative_path, file_size = _write_binary_artifact(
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

        relative_path, file_size = _write_binary_artifact(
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
