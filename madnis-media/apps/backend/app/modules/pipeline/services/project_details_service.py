"""Project details service for comprehensive pipeline observability."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.core.exceptions import ProjectNotFoundError
from app.db.repository import (
    AssetRepository,
    ProjectRepository,
    ShotRepository,
    get_asset_repository,
    get_project_repository,
    get_shot_repository,
)
from app.pipeline.bundle_store import ProductionBundleStore
from app.pipeline.orchestrator import get_pipeline_orchestrator
from app.pipeline.phases import PipelineStatus

logger = logging.getLogger(__name__)


class GenerationAttempt:
    """A single generation attempt with full metadata."""

    def __init__(
        self,
        id: UUID,
        attempt_number: int,
        status: str,
        prompt_text: str | None = None,
        negative_prompt: str | None = None,
        full_prompt: str | None = None,
        generation_params: dict[str, Any] | None = None,
        provider: str | None = None,
        model: str | None = None,
        seed: int | None = None,
        inference_time_ms: int | None = None,
        error_message: str | None = None,
        qc_score: int | None = None,
        qc_issues: list[str] | None = None,
        qc_suggestions: list[str] | None = None,
        created_at: str | None = None,
    ):
        self.id = id
        self.attempt_number = attempt_number
        self.status = status
        self.prompt_text = prompt_text
        self.negative_prompt = negative_prompt
        self.full_prompt = full_prompt
        self.generation_params = generation_params or {}
        self.provider = provider
        self.model = model
        self.seed = seed
        self.inference_time_ms = inference_time_ms
        self.error_message = error_message
        self.qc_score = qc_score
        self.qc_issues = qc_issues or []
        self.qc_suggestions = qc_suggestions or []
        self.created_at = created_at


class ReferenceImage:
    """A reference image used in generation."""

    def __init__(
        self,
        id: str,
        url: str,
        thumbnail: str,
        type: str,
        name: str,
        weight: float = 1.0,
    ):
        self.id = id
        self.url = url
        self.thumbnail = thumbnail
        self.type = type
        self.name = name
        self.weight = weight


class QCResult:
    """Quality control result for an asset."""

    def __init__(
        self,
        score: int,
        passed: bool,
        issues: list[str],
        suggestions: list[str],
    ):
        self.score = score
        self.passed = passed
        self.issues = issues
        self.suggestions = suggestions


class AssetDetails:
    """Complete audit information for an asset."""

    def __init__(
        self,
        id: str,
        type: str,
        name: str,
        status: str,
        thumbnail: str | None = None,
        file_url: str | None = None,
        prompt: dict[str, str] | None = None,
        generation_params: dict[str, Any] | None = None,
        references: list[ReferenceImage] | None = None,
        qc_result: QCResult | None = None,
        generation_history: list[GenerationAttempt] | None = None,
        created_at: str | None = None,
        updated_at: str | None = None,
        inference_time_ms: int | None = None,
        shot_id: str | None = None,
        character_id: str | None = None,
        location_id: str | None = None,
    ):
        self.id = id
        self.type = type
        self.name = name
        self.status = status
        self.thumbnail = thumbnail
        self.file_url = file_url
        self.prompt = prompt or {"positive": "", "negative": "", "full": ""}
        self.generation_params = generation_params or {}
        self.references = references or []
        self.qc_result = qc_result
        self.generation_history = generation_history or []
        self.created_at = created_at
        self.updated_at = updated_at
        self.inference_time_ms = inference_time_ms
        self.shot_id = shot_id
        self.character_id = character_id
        self.location_id = location_id


class DialogueLine:
    """A line of dialogue in a shot."""

    def __init__(
        self,
        character_id: str,
        character_name: str,
        line: str,
        emotion: str | None = None,
        delivery_note: str | None = None,
    ):
        self.character_id = character_id
        self.character_name = character_name
        self.line = line
        self.emotion = emotion
        self.delivery_note = delivery_note


class ShotDetails:
    """Complete audit information for a shot."""

    def __init__(
        self,
        id: str,
        number: int,
        status: str,
        duration: float,
        shot_type: str,
        camera_movement: str | None = None,
        action_description: str | None = None,
        emotional_beat: str | None = None,
        dialogue: list[DialogueLine] | None = None,
        characters_present: list[str] | None = None,
        location_id: str | None = None,
        continuity_notes: list[str] | None = None,
        prompt: dict[str, Any] | None = None,
        frame_asset: AssetDetails | None = None,
        video_asset: AssetDetails | None = None,
        audio_assets: list[AssetDetails] | None = None,
        character_refs: list[AssetDetails] | None = None,
        location_ref: AssetDetails | None = None,
        continuity_chain: dict[str, Any] | None = None,
    ):
        self.id = id
        self.number = number
        self.status = status
        self.duration = duration
        self.shot_type = shot_type
        self.camera_movement = camera_movement
        self.action_description = action_description
        self.emotional_beat = emotional_beat
        self.dialogue = dialogue or []
        self.characters_present = characters_present or []
        self.location_id = location_id
        self.continuity_notes = continuity_notes or []
        self.prompt = prompt or {}
        self.frame_asset = frame_asset
        self.video_asset = video_asset
        self.audio_assets = audio_assets or []
        self.character_refs = character_refs or []
        self.location_ref = location_ref
        self.continuity_chain = continuity_chain or {}


class PhaseDetails:
    """Audit entry for a pipeline phase."""

    def __init__(
        self,
        phase: str,
        phase_number: int,
        status: str,
        started_at: str | None = None,
        completed_at: str | None = None,
        duration_seconds: float | None = None,
        inputs: dict[str, Any] | None = None,
        outputs: dict[str, Any] | None = None,
        events: list[dict[str, Any]] | None = None,
        error: str | None = None,
    ):
        self.phase = phase
        self.phase_number = phase_number
        self.status = status
        self.started_at = started_at
        self.completed_at = completed_at
        self.duration_seconds = duration_seconds
        self.inputs = inputs or {}
        self.outputs = outputs or {}
        self.events = events or []
        self.error = error


class ProjectArtifact:
    """Persisted intermediate artifact for live packet inspection."""

    def __init__(
        self,
        id: str,
        run_id: str | None,
        node_id: str | None,
        sequence: int | None,
        phase: str,
        source_type: str,
        source_id: str,
        artifact_kind: str,
        title: str,
        status: str,
        created_at: str | None = None,
        updated_at: str | None = None,
        preview_text: str | None = None,
        full_text: str | None = None,
        url: str | None = None,
        thumbnail_url: str | None = None,
        mime_type: str | None = None,
        metadata: dict[str, Any] | None = None,
        parent_artifact_id: str | None = None,
        visibility: str | None = None,
    ):
        self.id = id
        self.run_id = run_id
        self.node_id = node_id
        self.sequence = sequence
        self.phase = phase
        self.source_type = source_type
        self.source_id = source_id
        self.artifact_kind = artifact_kind
        self.title = title
        self.status = status
        self.created_at = created_at
        self.updated_at = updated_at
        self.preview_text = preview_text
        self.full_text = full_text
        self.url = url
        self.thumbnail_url = thumbnail_url
        self.mime_type = mime_type
        self.metadata = metadata or {}
        self.parent_artifact_id = parent_artifact_id
        self.visibility = visibility


class LivePacket:
    """Realtime packet seed for project details hydration."""

    def __init__(
        self,
        run_id: str | None,
        current_phase: str,
        overall_progress: float,
        live_generations: list[dict[str, Any]] | None = None,
        artifacts: list[ProjectArtifact] | None = None,
    ):
        self.run_id = run_id
        self.current_phase = current_phase
        self.overall_progress = overall_progress
        self.live_generations = live_generations or []
        self.artifacts = artifacts or []


class ProjectDetails:
    """Complete audit for a project."""

    def __init__(
        self,
        project_id: str,
        project_name: str,
        idea_document: dict[str, Any] | None = None,
        creative_brief: dict[str, Any] | None = None,
        master_script: dict[str, Any] | None = None,
        phases: list[PhaseDetails] | None = None,
        assets: list[AssetDetails] | None = None,
        shots: list[ShotDetails] | None = None,
        generation_stats: dict[str, Any] | None = None,
        live_packet: LivePacket | None = None,
    ):
        self.project_id = project_id
        self.project_name = project_name
        self.idea_document = idea_document or {}
        self.creative_brief = creative_brief or {}
        self.master_script = master_script or {}
        self.phases = phases or []
        self.assets = assets or []
        self.shots = shots or []
        self.generation_stats = generation_stats or {}
        self.live_packet = live_packet or LivePacket(
            run_id=None,
            current_phase="idle",
            overall_progress=0.0,
        )


class ProjectDetailsService:
    """Service for retrieving and managing audit data."""

    def __init__(
        self,
        project_repo: ProjectRepository | None = None,
        asset_repo: AssetRepository | None = None,
        shot_repo: ShotRepository | None = None,
    ):
        self.project_repo = project_repo or get_project_repository()
        self.asset_repo = asset_repo or get_asset_repository()
        self.shot_repo = shot_repo or get_shot_repository()
        self.bundle_store = ProductionBundleStore()
        self.orchestrator = get_pipeline_orchestrator()

    async def get_project_details(self, project_id: UUID) -> ProjectDetails:
        """Get complete details for a project."""
        logger.info("Getting project details", extra={"project_id": str(project_id)})

        # Get project data
        project = await self.project_repo.get_by_id(project_id)
        if not project:
            raise ProjectNotFoundError(str(project_id))

        project_name = project.get("name", "Untitled Project")

        # Get pipeline state from orchestrator
        pipeline_status = await self.orchestrator.get_status(project_id)
        if pipeline_status is None:
            persisted_status = project.get("pipeline_status")
            if isinstance(persisted_status, dict) and persisted_status:
                try:
                    pipeline_status = PipelineStatus.model_validate(persisted_status)
                except Exception:
                    pipeline_status = None
        context = await self.orchestrator.get_context(project_id)

        # Parse idea document
        idea_document_data = project.get("idea_document", {})
        idea_document = self._parse_idea_document(idea_document_data)

        # Parse master script first (needed for creative brief fallback)
        master_script_data = project.get("master_script", {})
        master_script = self._parse_master_script(master_script_data)

        # Parse creative brief (with fallback to master_script characters)
        creative_brief_data = project.get("creative_brief", {})
        creative_brief = self._parse_creative_brief(
            creative_brief_data, master_script.get("characters")
        )

        # Get phases details
        phases = self._get_phases_details(pipeline_status, context)
        live_packet = self._build_live_packet(pipeline_status, context)

        # Get assets details
        assets = await self._get_assets_details(project_id, context)

        # Get shots details
        shots = await self._get_shots_details(project_id, context, assets)

        # Calculate generation stats
        generation_stats = self._calculate_generation_stats(assets)

        return ProjectDetails(
            project_id=str(project_id),
            project_name=project_name,
            idea_document=idea_document,
            creative_brief=creative_brief,
            master_script=master_script,
            phases=phases,
            assets=assets,
            shots=shots,
            generation_stats=generation_stats,
            live_packet=live_packet,
        )

    async def get_asset_details(self, project_id: UUID, asset_id: str) -> AssetDetails | None:
        """Get detailed audit for a specific asset."""
        logger.info(
            "Getting asset details",
            extra={"project_id": str(project_id), "asset_id": asset_id},
        )

        # Get asset data
        try:
            asset_uuid = UUID(asset_id)
            asset_record = await self.asset_repo.get_by_id(asset_uuid)
            if asset_record and str(asset_record.get("project_id")) != str(project_id):
                logger.warning(
                    "Rejected cross-project asset details request",
                    extra={
                        "project_id": str(project_id),
                        "asset_id": asset_id,
                        "asset_project_id": str(asset_record.get("project_id")),
                    },
                )
                asset_record = None
        except (ValueError, Exception):
            # Try finding by metadata
            assets = await self.asset_repo.get_by_project(project_id)
            asset_record = next((a for a in assets if str(a.get("id")) == asset_id), None)

        if not asset_record:
            return None

        # Get pipeline context for additional metadata
        context = await self.orchestrator.get_context(project_id)

        return self._build_asset_details_entry(asset_record, context)

    async def get_shot_details(self, project_id: UUID, shot_id: str) -> ShotDetails | None:
        """Get detailed audit for a specific shot."""
        logger.info(
            "Getting shot details",
            extra={"project_id": str(project_id), "shot_id": shot_id},
        )

        # Get shot data
        shots = await self.shot_repo.get_by_project(project_id)
        shot_record = next(
            (s for s in shots if s.get("shot_id") == shot_id or str(s.get("id")) == shot_id),
            None,
        )

        if not shot_record:
            return None

        # Get pipeline context
        context = await self.orchestrator.get_context(project_id)

        # Get assets for this shot
        assets = await self._get_assets_details(project_id, context)

        return self._build_shot_details_entry(shot_record, context, assets)

    async def get_prompt_details(self, project_id: UUID, prompt_id: str) -> dict[str, Any]:
        """Get the lineage/evolution of a prompt."""
        logger.info(
            "Getting prompt details",
            extra={"project_id": str(project_id), "prompt_id": prompt_id},
        )

        context = await self.orchestrator.get_context(project_id)
        shot_prompts = self._normalize_shot_prompts(context.get("shot_prompts"))

        # Get current prompt
        current_prompt = shot_prompts.get(prompt_id, {})

        # Get prompt versions from context if available
        prompt_versions_ctx = context.get("prompt_versions", {})
        if isinstance(prompt_versions_ctx, dict):
            prompt_versions = prompt_versions_ctx.get(prompt_id, [])
        else:
            prompt_versions = []

        # Get assets generated from this prompt
        assets = await self._get_assets_details(project_id, context)
        generated_assets = [
            {
                "id": a.id,
                "type": a.type,
                "name": a.name,
                "thumbnail": a.thumbnail,
                "status": a.status,
                "created_at": a.created_at,
            }
            for a in assets
            if a.shot_id == prompt_id or a.id == prompt_id
        ]

        return {
            "current": {
                "id": prompt_id,
                "text": current_prompt.get("prompt", ""),
                "negative_prompt": current_prompt.get("negative_prompt", ""),
                "generation_params": current_prompt.get("generation_params", {}),
                "asset_references": current_prompt.get("asset_references", {}),
                "updated_at": current_prompt.get("updated_at"),
            },
            "versions": prompt_versions,
            "generated_assets": generated_assets,
        }

    def _parse_idea_document(self, data: dict[str, Any]) -> dict[str, Any]:
        """Parse idea document from project data."""
        return {
            "raw_idea": data.get("raw_idea", ""),
            "clarifications": data.get("clarifications", []),
            "creative_summary": data.get("creative_summary", ""),
            "dimension_scores": data.get("dimension_scores", {}),
            "total_confidence": data.get("total_confidence", 0.0),
        }

    def _parse_creative_brief(
        self, data: dict[str, Any], master_script_characters: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Parse creative brief from project data.

        Falls back to master_script.characters if creative_brief.main_characters is empty,
        since characters are stored in master_script after script generation.
        """
        main_characters = data.get("main_characters", [])

        # If no characters in creative_brief but we have master_script characters, convert them
        if not main_characters and master_script_characters:
            main_characters = [
                {
                    "character_id": char_id,
                    "name": char_data.get("name", ""),
                    "role": char_data.get("role", ""),
                    "description": char_data.get("description", ""),
                }
                for char_id, char_data in master_script_characters.items()
            ]

        return {
            "title": data.get("title", ""),
            "logline": data.get("logline", ""),
            "main_characters": main_characters,
            "setting": data.get("setting", ""),
            "visual_tone": data.get("visual_tone", ""),
            "target_duration": data.get("target_duration", 60),
            "technical_specs": data.get("technical_specs", {}),
        }

    def _parse_master_script(self, data: dict[str, Any]) -> dict[str, Any]:
        """Parse master script from project data."""
        return {
            "metadata": data.get("metadata", {}),
            "style_guide": data.get("style_guide", {}),
            "characters": data.get("characters", {}),
            "locations": data.get("locations", {}),
            "props": data.get("props", {}),
            "shots": data.get("shots", []),
        }

    def _normalize_shot_prompts(
        self,
        shot_prompts: Any,
    ) -> dict[str, dict[str, Any]]:
        """Normalize shot prompts from list/dict context formats."""
        if isinstance(shot_prompts, dict):
            return {
                str(key): value for key, value in shot_prompts.items() if isinstance(value, dict)
            }
        if isinstance(shot_prompts, list):
            normalized: dict[str, dict[str, Any]] = {}
            for item in shot_prompts:
                if not isinstance(item, dict):
                    continue
                shot_id = str(item.get("shot_id") or item.get("id") or "").strip()
                if not shot_id:
                    continue
                normalized[shot_id] = item
            return normalized
        return {}

    def _get_phases_details(
        self,
        pipeline_status: Any,
        context: dict[str, Any],
    ) -> list[PhaseDetails]:
        """Get audit entries for all pipeline phases."""
        phase_names = [
            "ideation",
            "script_generation",
            "asset_generation",
            "shot_prompt_building",
            "frame_generation",
            "video_generation",
            "audio_production",
            "assembly_export",
        ]

        phases = []
        details_log = context.get("audit_log", [])

        for i, phase_name in enumerate(phase_names):
            phase_num = i

            # Find details entries for this phase
            phase_entries = [entry for entry in details_log if entry.get("phase") == phase_num]

            # Determine status
            status = "pending"
            started_at = None
            completed_at = None
            duration = None
            error = None

            if pipeline_status:
                current_phase = getattr(pipeline_status, "current_phase", 0)
                current_status = getattr(pipeline_status, "status", "pending")

                if phase_num < current_phase:
                    status = "completed"
                elif phase_num == current_phase:
                    status = "in_progress" if current_status == "running" else current_status

            # Get timestamps from details entries
            start_entry = next((e for e in phase_entries if e.get("action") == "started"), None)
            complete_entry = next(
                (e for e in phase_entries if e.get("action") == "completed"), None
            )
            error_entry = next((e for e in phase_entries if e.get("action") == "failed"), None)

            if start_entry:
                started_at = start_entry.get("timestamp")
            if complete_entry:
                completed_at = complete_entry.get("timestamp")
            if error_entry:
                error = error_entry.get("error_message")
                status = "failed"

            # Calculate duration
            if started_at and completed_at:
                try:
                    from datetime import datetime

                    start_dt = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
                    end_dt = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
                    duration = (end_dt - start_dt).total_seconds()
                except Exception:
                    pass

            phases.append(
                PhaseDetails(
                    phase=phase_name,
                    phase_number=phase_num,
                    status=status,
                    started_at=started_at,
                    completed_at=completed_at,
                    duration_seconds=duration,
                    inputs={},
                    outputs={},
                    events=phase_entries,
                    error=error,
                )
            )

        return phases

    def _build_live_packet(
        self,
        pipeline_status: Any,
        context: dict[str, Any],
    ) -> LivePacket:
        current_phase = "idle"
        overall_progress = 0.0

        if pipeline_status:
            phase_value = getattr(pipeline_status, "current_phase", "idle")
            if hasattr(phase_value, "name"):
                current_phase = str(phase_value.name).lower()
            else:
                current_phase = str(phase_value).lower()
            overall_progress = float(getattr(pipeline_status, "overall_progress", 0.0) or 0.0)
        run_id = getattr(pipeline_status, "run_id", None) if pipeline_status else None

        live_generations = context.get("live_generations")
        normalized_live_generations = (
            sorted(
                [item for item in live_generations if isinstance(item, dict)],
                key=lambda item: str(item.get("updated_at") or item.get("started_at") or ""),
                reverse=True,
            )
            if isinstance(live_generations, list)
            else []
        )

        raw_artifacts = context.get("artifacts")
        artifacts: list[ProjectArtifact] = []
        if isinstance(raw_artifacts, list):
            for item in raw_artifacts:
                if not isinstance(item, dict):
                    continue
                artifacts.append(
                    ProjectArtifact(
                        id=str(item.get("id") or ""),
                        run_id=str(item.get("run_id") or "") or run_id,
                        node_id=str(item.get("node_id") or "") or None,
                        sequence=(
                            int(item.get("sequence")) if item.get("sequence") is not None else None
                        ),
                        phase=str(item.get("phase") or ""),
                        source_type=str(item.get("source_type") or ""),
                        source_id=str(item.get("source_id") or ""),
                        artifact_kind=str(item.get("artifact_kind") or "text"),
                        title=str(item.get("title") or ""),
                        status=str(item.get("status") or "pending"),
                        created_at=item.get("created_at"),
                        updated_at=item.get("updated_at"),
                        preview_text=item.get("preview_text"),
                        full_text=item.get("full_text"),
                        url=item.get("url"),
                        thumbnail_url=item.get("thumbnail_url"),
                        mime_type=item.get("mime_type"),
                        metadata=(
                            item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
                        ),
                        parent_artifact_id=item.get("parent_artifact_id"),
                        visibility=str(item.get("visibility") or "") or None,
                    )
                )
            artifacts.sort(
                key=lambda artifact: str(artifact.updated_at or artifact.created_at or ""),
                reverse=True,
            )

        return LivePacket(
            run_id=run_id,
            current_phase=current_phase,
            overall_progress=overall_progress,
            live_generations=normalized_live_generations,
            artifacts=artifacts,
        )

    async def _get_assets_details(
        self, project_id: UUID, context: dict[str, Any]
    ) -> list[AssetDetails]:
        """Get details entries for all assets in a project."""
        asset_records = await self.asset_repo.get_by_project(project_id)

        assets = []
        for record in asset_records:
            entry = self._build_asset_details_entry(record, context)
            if entry:
                assets.append(entry)

        return assets

    def _build_asset_details_entry(
        self, record: dict[str, Any], context: dict[str, Any]
    ) -> AssetDetails | None:
        """Build an AssetDetails from a database record."""
        try:
            asset_id = str(record.get("id", ""))
            metadata = record.get("metadata", {})
            asset_type = record.get("asset_type", "image")

            # Build prompt info
            prompt_text = record.get("generation_prompt") or ""
            full_prompt = metadata.get("full_generation_prompt") or prompt_text or ""
            negative_prompt = metadata.get("negative_prompt") or ""

            # Build generation params
            generation_params = metadata.get("generation_params", {})
            if not generation_params:
                # Extract from metadata
                generation_params = {
                    "provider": metadata.get("provider"),
                    "model": metadata.get("model"),
                    "seed": metadata.get("seed"),
                    "width": metadata.get("width"),
                    "height": metadata.get("height"),
                }

            # Build QC result
            qc_result = None
            qc_score = record.get("quality_score") or metadata.get("qc_score")
            if qc_score is not None:
                qc_issues = metadata.get("qc_issues", [])
                qc_suggestions = metadata.get("qc_suggestions", [])
                qc_passed = qc_score >= 70
                qc_result = QCResult(
                    score=qc_score,
                    passed=qc_passed,
                    issues=qc_issues,
                    suggestions=qc_suggestions,
                )

            # Build references from context
            references = []
            asset_references = metadata.get("asset_references", {})
            for ref_type, ref_data in asset_references.items():
                if isinstance(ref_data, dict):
                    references.append(
                        ReferenceImage(
                            id=ref_data.get("id", ""),
                            url=ref_data.get("url", ""),
                            thumbnail=ref_data.get("thumbnail", ""),
                            type=ref_type,
                            name=ref_data.get("name", ref_type),
                            weight=ref_data.get("weight", 1.0),
                        )
                    )

            # Get generation history from context
            generation_history = []
            attempts = context.get("generation_attempts", {}).get(asset_id, [])
            for attempt in attempts:
                generation_history.append(
                    GenerationAttempt(
                        id=attempt.get("id"),
                        attempt_number=attempt.get("attempt_number", 1),
                        status=attempt.get("status", "pending"),
                        prompt_text=attempt.get("prompt_text"),
                        generation_params=attempt.get("generation_params"),
                        provider=attempt.get("provider"),
                        model=attempt.get("model"),
                        seed=attempt.get("seed"),
                        inference_time_ms=attempt.get("inference_time_ms"),
                        error_message=attempt.get("error_message"),
                        qc_score=attempt.get("qc_score"),
                        created_at=attempt.get("created_at"),
                    )
                )

            return AssetDetails(
                id=asset_id,
                type=asset_type,
                name=metadata.get("name", asset_type),
                status=record.get("status", "pending"),
                thumbnail=record.get("thumbnail_url") or record.get("file_url"),
                file_url=record.get("file_url"),
                prompt={
                    "positive": prompt_text,
                    "negative": negative_prompt,
                    "full": full_prompt,
                },
                generation_params=generation_params,
                references=references,
                qc_result=qc_result,
                generation_history=generation_history,
                created_at=record.get("created_at"),
                updated_at=record.get("updated_at"),
                inference_time_ms=metadata.get("inference_time_ms"),
                shot_id=metadata.get("shot_id"),
                character_id=metadata.get("character_id"),
                location_id=metadata.get("location_id"),
            )
        except Exception as e:
            logger.error(f"Error building asset details entry: {e}")
            return None

    async def _get_shots_details(
        self, project_id: UUID, context: dict[str, Any], assets: list[AssetDetails]
    ) -> list[ShotDetails]:
        """Get details entries for all shots in a project."""
        shot_records = await self.shot_repo.get_by_project(project_id)

        shots: list[ShotDetails] = []
        for record in shot_records:
            entry = self._build_shot_details_entry(record, context, assets)
            if entry:
                shots.append(entry)

        # Sort by order_index
        shots.sort(key=lambda s: s.number)

        # Build continuity chains
        for i, shot in enumerate(shots):
            continuity = {}
            if i > 0:
                previous_frame_asset = shots[i - 1].frame_asset
                continuity["previous_shot"] = {
                    "id": shots[i - 1].id,
                    "number": shots[i - 1].number,
                    "thumbnail": previous_frame_asset.thumbnail if previous_frame_asset else None,
                }
            if i < len(shots) - 1:
                next_frame_asset = shots[i + 1].frame_asset
                continuity["next_shot"] = {
                    "id": shots[i + 1].id,
                    "number": shots[i + 1].number,
                    "thumbnail": next_frame_asset.thumbnail if next_frame_asset else None,
                }
            shot.continuity_chain = continuity

        return shots

    def _build_shot_details_entry(
        self,
        record: dict[str, Any],
        context: dict[str, Any],
        assets: list[AssetDetails],
    ) -> ShotDetails | None:
        """Build a ShotDetails from a database record."""
        try:
            shot_id = record.get("shot_id") or str(record.get("id", ""))
            shot_num = record.get("order_index", 0)

            # Get prompt for this shot
            shot_prompts = self._normalize_shot_prompts(context.get("shot_prompts"))
            prompt_data = shot_prompts.get(shot_id, {})
            prompt = {
                "text": prompt_data.get("prompt", ""),
                "negative": prompt_data.get("negative_prompt", ""),
                "params": prompt_data.get("generation_params", {}),
                "references": prompt_data.get("asset_references", {}),
            }

            # Parse dialogue
            dialogue_data = record.get("dialogue", [])
            dialogue = []
            for d in dialogue_data:
                dialogue.append(
                    DialogueLine(
                        character_id=d.get("character_id", ""),
                        character_name=d.get("character_name", d.get("character_id", "")),
                        line=d.get("line", ""),
                        emotion=d.get("emotion"),
                        delivery_note=d.get("delivery_note"),
                    )
                )

            # Find related assets
            shot_assets = [a for a in assets if a.shot_id == shot_id]
            frame_asset = next((a for a in shot_assets if a.type == "start_frame"), None)
            video_asset = next((a for a in shot_assets if a.type == "video_clip"), None)
            audio_assets = [a for a in shot_assets if a.type.startswith("audio_")]

            # Get character and location refs
            character_ids = record.get("characters_present", [])
            location_id = record.get("location_id")

            character_refs = [a for a in assets if a.character_id in character_ids]
            location_ref = next((a for a in assets if a.location_id == location_id), None)

            return ShotDetails(
                id=shot_id,
                number=shot_num,
                status=record.get("status", "pending"),
                duration=record.get("duration_seconds", 0),
                shot_type=record.get("shot_type", "medium_shot"),
                camera_movement=record.get("camera_movement"),
                action_description=record.get("action_description"),
                emotional_beat=record.get("emotional_beat"),
                dialogue=dialogue,
                characters_present=character_ids,
                location_id=location_id,
                continuity_notes=record.get("continuity_notes", []),
                prompt=prompt,
                frame_asset=frame_asset,
                video_asset=video_asset,
                audio_assets=audio_assets,
                character_refs=character_refs,
                location_ref=location_ref,
                continuity_chain={},
            )
        except Exception as e:
            logger.error(f"Error building shot details entry: {e}")
            return None

    def _calculate_generation_stats(self, assets: list[AssetDetails]) -> dict[str, Any]:
        """Calculate generation statistics from assets."""
        total = len(assets)
        if total == 0:
            return {
                "total_assets": 0,
                "successful": 0,
                "failed": 0,
                "avg_qc_score": 0,
            }

        successful = sum(1 for a in assets if a.status in ("complete", "completed", "approved"))
        failed = sum(1 for a in assets if a.status == "failed")

        qc_scores = [a.qc_result.score for a in assets if a.qc_result and a.qc_result.score]
        avg_qc = sum(qc_scores) / len(qc_scores) if qc_scores else 0

        return {
            "total_assets": total,
            "successful": successful,
            "failed": failed,
            "avg_qc_score": round(avg_qc, 2),
            "success_rate": round(successful / total * 100, 2) if total > 0 else 0,
        }


_project_details_service: ProjectDetailsService | None = None


def get_project_details_service(
    project_repo: ProjectRepository | None = None,
    asset_repo: AssetRepository | None = None,
    shot_repo: ShotRepository | None = None,
) -> ProjectDetailsService:
    """Build or reuse the current project details service."""
    global _project_details_service

    if (
        _project_details_service is not None
        and project_repo is None
        and asset_repo is None
        and shot_repo is None
    ):
        return _project_details_service

    _project_details_service = ProjectDetailsService(
        project_repo=project_repo,
        asset_repo=asset_repo,
        shot_repo=shot_repo,
    )
    return _project_details_service
