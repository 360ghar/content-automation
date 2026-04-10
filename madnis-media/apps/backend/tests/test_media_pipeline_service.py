from __future__ import annotations

import asyncio

import pytest

from app.core.config import settings
from app.services.media_pipeline_service import GeneratedMediaAsset, MediaPipelineService


def _run(coro):
    return asyncio.run(coro)


def test_generate_video_clip_fails_over_after_primary_timeout_threshold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = MediaPipelineService()
    started: list[str] = []

    monkeypatch.setattr(settings, "VEO3_API_URL", "https://veo3.example.com")
    monkeypatch.setattr(settings, "VEO3_API_KEY", "veo-key")
    monkeypatch.setattr(settings, "VIDEO_PROVIDER_API_URL", "https://video.example.com")
    monkeypatch.setattr(settings, "VIDEO_PROVIDER_API_KEY", "video-key")
    monkeypatch.setattr(settings, "VIDEO_PROVIDER_FALLBACK_API_URL", None)
    monkeypatch.setattr(settings, "VIDEO_PROVIDER_FALLBACK_API_KEY", None)
    service._video_failover_timeout_seconds = 0.01

    async def fake_request_media_payload(
        *,
        endpoint,
        payload,
        api_key,
        provider,
        expected_type,
    ) -> GeneratedMediaAsset:
        _ = (endpoint, payload, api_key, expected_type)
        started.append(provider)
        if provider == "veo3":
            await asyncio.sleep(0.05)
            return GeneratedMediaAsset(
                bytes_data=b"primary-video",
                extension="mp4",
                provider=provider,
                metadata={"source": "primary"},
            )
        if provider == "video_provider":
            return GeneratedMediaAsset(
                bytes_data=b"video",
                extension="mp4",
                provider=provider,
                metadata={"source": "fallback"},
            )
        raise AssertionError(f"Unexpected provider: {provider}")

    monkeypatch.setattr(service, "_request_media_payload", fake_request_media_payload)

    async def scenario() -> None:
        asset = await service.generate_video_clip(
            prompt="ocean scene",
            duration_seconds=5,
            start_frame_url=None,
            shot_id="shot-1",
        )
        assert asset.provider == "video_provider"
        await service.close()

    _run(scenario())
    assert started == ["veo3", "video_provider"]
