from __future__ import annotations

from typing import cast
from uuid import uuid4

import pytest

from app.pipeline.phases import STAGE_PHASES, Phase, PipelineStage, get_stage_for_phase
from app.pipeline.readiness import evaluate_pipeline_readiness


def test_readiness_blocks_video_stage_without_video_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.pipeline.readiness.settings.VEO3_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.VIDEO_PROVIDER_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.VIDEO_PROVIDER_FALLBACK_API_URL", None)
    monkeypatch.setattr(
        "app.pipeline.readiness.settings.ASSEMBLY_API_URL", "https://assembly.example"
    )
    monkeypatch.setattr("app.pipeline.readiness.settings.ASSEMBLY_USE_LOCAL_FFMPEG", False)

    report = evaluate_pipeline_readiness(
        project_id=uuid4(),
        target_stage=PipelineStage.ASSEMBLY,
        skip_audio=True,
        qc_required=False,
        require_approval=False,
    )

    assert report.ready is False
    assert report.blockers[0].code == "missing_video_provider"
    assert report.recommended_scope == {
        "target_stage": PipelineStage.IMAGES.value,
        "skip_audio": True,
        "qc_required": False,
        "require_approval": False,
    }


def test_readiness_allows_assembly_when_video_and_assembly_are_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.pipeline.readiness.settings.VEO3_API_URL", "https://video.example")
    monkeypatch.setattr("app.pipeline.readiness.settings.VIDEO_PROVIDER_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.VIDEO_PROVIDER_FALLBACK_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.AUDIO_TTS_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.SUNO_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.AUDIO_MUSIC_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.AUDIO_SFX_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.ELEVENLABS_API_KEY", None)
    monkeypatch.setattr(
        "app.pipeline.readiness.settings.ASSEMBLY_API_URL", "https://assembly.example"
    )
    monkeypatch.setattr("app.pipeline.readiness.settings.ASSEMBLY_USE_LOCAL_FFMPEG", False)

    report = evaluate_pipeline_readiness(
        project_id=uuid4(),
        target_stage=PipelineStage.ASSEMBLY,
        skip_audio=True,
        qc_required=True,
        require_approval=True,
    )

    assert report.ready is True
    assert report.blockers == []
    assert report.recommended_scope == {
        "target_stage": PipelineStage.ASSEMBLY.value,
        "skip_audio": True,
        "qc_required": True,
        "require_approval": True,
    }
    assert report.qc_required is True
    assert report.require_approval is True


def test_stage_phase_catalog_maps_every_phase_exactly_once() -> None:
    mapped_phases = [phase for phases in STAGE_PHASES.values() for phase in phases]

    assert len(mapped_phases) == len(set(mapped_phases))
    assert set(mapped_phases) == set(Phase)

    for stage, phases in STAGE_PHASES.items():
        for phase in phases:
            assert get_stage_for_phase(phase) == stage


def test_get_stage_for_phase_raises_for_unmapped_phase_values() -> None:
    with pytest.raises(ValueError, match="Unmapped phase"):
        get_stage_for_phase(cast(Phase, 999))
