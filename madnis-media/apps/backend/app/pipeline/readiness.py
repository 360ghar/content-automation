from __future__ import annotations

import shutil
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.config import settings
from app.pipeline.phases import PipelineStage, stage_index


class PipelineReadinessBlocker(BaseModel):
    code: str
    stage: PipelineStage
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class PipelineReadinessReport(BaseModel):
    ready: bool
    target_stage: PipelineStage
    skip_audio: bool
    qc_required: bool
    require_approval: bool
    blockers: list[PipelineReadinessBlocker] = Field(default_factory=list)
    recommended_scope: dict[str, Any] = Field(default_factory=dict)


class PipelineScopeResolution(BaseModel):
    target_stage: PipelineStage
    skip_audio: bool
    qc_required: bool
    require_approval: bool


def _resolve_pipeline_scope_model(preferences: dict[str, Any] | None) -> PipelineScopeResolution:
    values = preferences if isinstance(preferences, dict) else {}
    target_stage_raw = str(values.get("target_stage") or PipelineStage.ASSEMBLY.value)
    try:
        target_stage = PipelineStage(target_stage_raw)
    except ValueError:
        target_stage = PipelineStage.ASSEMBLY

    return PipelineScopeResolution(
        target_stage=target_stage,
        skip_audio=bool(values.get("skip_audio", False)),
        qc_required=bool(values.get("qc_required", settings.PROJECT_DEFAULT_QC_REQUIRED)),
        require_approval=bool(
            values.get("require_approval", settings.PROJECT_DEFAULT_REQUIRE_APPROVAL)
        ),
    )


def resolve_pipeline_scope(
    preferences: dict[str, Any] | None,
) -> tuple[PipelineStage, bool, bool, bool]:
    scope = _resolve_pipeline_scope_model(preferences)
    return (
        scope.target_stage,
        scope.skip_audio,
        scope.qc_required,
        scope.require_approval,
    )


def _targets_at_least(target_stage: PipelineStage, stage: PipelineStage) -> bool:
    return stage_index(target_stage) >= stage_index(stage)


def _has_video_provider() -> bool:
    return bool(
        settings.VEO3_API_URL
        or settings.VIDEO_PROVIDER_API_URL
        or settings.VIDEO_PROVIDER_FALLBACK_API_URL
    )


def _has_audio_provider() -> bool:
    return bool(
        (settings.ELEVENLABS_API_KEY and settings.ELEVENLABS_TTS_API_URL)
        or settings.AUDIO_TTS_API_URL
        or settings.SUNO_API_URL
        or settings.AUDIO_MUSIC_API_URL
        or (settings.ELEVENLABS_API_KEY and settings.ELEVENLABS_SFX_API_URL)
        or settings.AUDIO_SFX_API_URL
    )


def _local_assembly_ready() -> tuple[bool, list[str]]:
    if not settings.ASSEMBLY_USE_LOCAL_FFMPEG:
        return False, []
    missing: list[str] = []
    if not shutil.which(settings.ASSEMBLY_FFMPEG_BIN):
        missing.append(settings.ASSEMBLY_FFMPEG_BIN)
    if not shutil.which(settings.ASSEMBLY_FFPROBE_BIN):
        missing.append(settings.ASSEMBLY_FFPROBE_BIN)
    return not missing, missing


def _has_assembly_backend() -> tuple[bool, dict[str, Any]]:
    if settings.ASSEMBLY_API_URL:
        return True, {"mode": "api"}

    local_ready, missing_binaries = _local_assembly_ready()
    if local_ready:
        return True, {"mode": "local_ffmpeg"}

    return False, {"mode": "local_ffmpeg", "missing_binaries": missing_binaries}


def _recommended_scope(
    target_stage: PipelineStage,
    skip_audio: bool,
    qc_required: bool,
    require_approval: bool,
    blockers: list[PipelineReadinessBlocker],
) -> dict[str, Any]:
    recommended_stage = target_stage
    recommended_skip_audio = skip_audio

    if any(blocker.code == "missing_video_provider" for blocker in blockers):
        recommended_stage = PipelineStage.IMAGES

    if any(blocker.code == "missing_audio_provider" for blocker in blockers):
        recommended_stage = PipelineStage.VIDEOS
        recommended_skip_audio = True

    if any(blocker.code == "missing_assembly_backend" for blocker in blockers):
        fallback_stage = PipelineStage.AUDIO if not recommended_skip_audio else PipelineStage.VIDEOS
        if stage_index(fallback_stage) < stage_index(recommended_stage):
            recommended_stage = fallback_stage

    resolved = PipelineScopeResolution(
        target_stage=recommended_stage,
        skip_audio=recommended_skip_audio,
        qc_required=qc_required,
        require_approval=require_approval,
    )
    return {
        "target_stage": resolved.target_stage.value,
        "skip_audio": resolved.skip_audio,
        "qc_required": resolved.qc_required,
        "require_approval": resolved.require_approval,
    }


def evaluate_pipeline_readiness(
    *,
    project_id: UUID,
    target_stage: PipelineStage,
    skip_audio: bool,
    qc_required: bool,
    require_approval: bool,
) -> PipelineReadinessReport:
    _ = project_id
    blockers: list[PipelineReadinessBlocker] = []

    if _targets_at_least(target_stage, PipelineStage.VIDEOS) and not _has_video_provider():
        blockers.append(
            PipelineReadinessBlocker(
                code="missing_video_provider",
                stage=PipelineStage.VIDEOS,
                message="No video provider is configured for clip generation.",
            )
        )

    if (
        _targets_at_least(target_stage, PipelineStage.AUDIO)
        and not skip_audio
        and not _has_audio_provider()
    ):
        blockers.append(
            PipelineReadinessBlocker(
                code="missing_audio_provider",
                stage=PipelineStage.AUDIO,
                message="No audio provider is configured for dialogue, music, or SFX generation.",
            )
        )

    if _targets_at_least(target_stage, PipelineStage.ASSEMBLY):
        assembly_ready, assembly_details = _has_assembly_backend()
        if not assembly_ready:
            blockers.append(
                PipelineReadinessBlocker(
                    code="missing_assembly_backend",
                    stage=PipelineStage.ASSEMBLY,
                    message=(
                        "No assembly backend is available. Configure the assembly API "
                        "or install ffmpeg and ffprobe."
                    ),
                    details=assembly_details,
                )
            )

    ready = not blockers
    return PipelineReadinessReport(
        ready=ready,
        target_stage=target_stage,
        skip_audio=skip_audio,
        qc_required=qc_required,
        require_approval=require_approval,
        blockers=blockers,
        recommended_scope=_recommended_scope(
            target_stage,
            skip_audio,
            qc_required,
            require_approval,
            blockers,
        ),
    )
