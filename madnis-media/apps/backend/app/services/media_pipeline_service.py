from __future__ import annotations

import asyncio
import base64
import logging
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.core.exceptions import AIServiceError
from app.services.circuit_breaker import CircuitBreakerRegistry
from app.services.media_pipeline_planner import (
    MediaProviderRequest,
    build_audio_mix_filters,
    build_color_grade_filter,
    build_video_provider_requests,
    build_xfade_filter_chain,
    format_concat_demuxer_list,
    map_contrast,
    map_saturation,
    map_temperature,
    resolve_export_profile,
    resolve_resolution,
)
from app.utils.storage import resolve_storage_root

logger = logging.getLogger(__name__)


@dataclass
class GeneratedMediaAsset:
    bytes_data: bytes
    extension: str
    provider: str
    metadata: dict[str, Any]


class MediaPipelineService:
    def __init__(self):
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(240.0))
        self._storage_root = resolve_storage_root()
        self._video_failover_timeout_seconds = settings.VIDEO_FAILOVER_TIMEOUT
        self._circuit_breakers = CircuitBreakerRegistry()
        # PRD #84: Cache voice IDs per character to reuse the same voice
        # across all dialogue lines for a given character.
        self._character_voice_cache: dict[str, str] = {}

    async def __aenter__(self) -> "MediaPipelineService":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    async def close(self) -> None:
        await self._client.aclose()

    async def generate_video_clip(
        self,
        *,
        prompt: str,
        duration_seconds: float,
        start_frame_url: str | None,
        shot_id: str,
        mode: str = "animated",
    ) -> GeneratedMediaAsset:
        if mode == "static_with_ken_burns" and start_frame_url:
            return await self._generate_ken_burns(
                start_frame_url=start_frame_url,
                duration_seconds=duration_seconds,
                shot_id=shot_id,
                prompt=prompt,
            )

        payload = {
            "model": settings.VIDEO_PROVIDER_MODEL,
            "prompt": prompt,
            "duration_seconds": duration_seconds,
            "start_frame_url": start_frame_url,
            "shot_id": shot_id,
        }
        providers = build_video_provider_requests(
            veo3_url=settings.VEO3_API_URL,
            veo3_api_key=settings.VEO3_API_KEY,
            primary_url=settings.VIDEO_PROVIDER_API_URL,
            primary_api_key=settings.VIDEO_PROVIDER_API_KEY,
            fallback_url=settings.VIDEO_PROVIDER_FALLBACK_API_URL,
            fallback_api_key=settings.VIDEO_PROVIDER_FALLBACK_API_KEY,
            failover_timeout_seconds=self._video_failover_timeout_seconds,
        )
        return await self._try_providers(
            providers,
            payload,
            operation_label="Video generation",
            expected_type="video",
        )

    async def _generate_ken_burns(
        self,
        *,
        start_frame_url: str,
        duration_seconds: float,
        shot_id: str,
        prompt: str,
    ) -> GeneratedMediaAsset:
        """Generate a Ken Burns zoom/pan effect from a static image using FFmpeg zoompan."""
        ffmpeg_bin = settings.ASSEMBLY_FFMPEG_BIN
        if not shutil.which(ffmpeg_bin):
            raise AIServiceError(f"FFmpeg binary not found: {ffmpeg_bin}")

        # Resolve the image to a local path (must be a local file for FFmpeg input)
        image_path = self._resolve_local_media_path(start_frame_url)
        if not image_path.exists():
            # If it's a remote URL, download it first
            if start_frame_url.startswith("http://") or start_frame_url.startswith("https://"):
                resp = await self._client.get(start_frame_url)
                resp.raise_for_status()
                image_data = resp.content
                project_tmp = self._storage_root / "projects" / "_ken_burns" / "tmp"
                project_tmp.mkdir(parents=True, exist_ok=True)
                image_path = project_tmp / f"{shot_id}_input.png"
                await asyncio.to_thread(image_path.write_bytes, image_data)
            else:
                raise AIServiceError(f"Ken Burns source image not found: {start_frame_url}")

        project_tmp = self._storage_root / "projects" / "_ken_burns" / "tmp"
        project_tmp.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(dir=project_tmp) as temp_dir:
            output_path = Path(temp_dir) / f"{shot_id}_kenburns.mp4"
            fps = 24
            total_frames = int(duration_seconds * fps)

            # zoompan: start at 100% zoom, end at 130% zoom (subtle Ken Burns effect)
            # The 'z' expression interpolates linearly from 1.0 to 1.3 across all frames.
            zoompan_filter = (
                f"zoompan=z='min(1.0+0.3*on/{total_frames}',1.5)':"
                f"d={total_frames}:fps={fps}:s=1920x1080"
            )

            await self._run_command(
                [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(image_path),
                    "-vf",
                    zoompan_filter,
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-an",
                    str(output_path),
                ],
                "Ken Burns generation",
            )

            return GeneratedMediaAsset(
                bytes_data=await self._read_file_chunks(output_path),
                extension="mp4",
                provider="ffmpeg_ken_burns",
                metadata={
                    "shot_id": shot_id,
                    "mode": "static_with_ken_burns",
                    "duration_seconds": duration_seconds,
                },
            )

    async def _request_media_payload_with_timeout(
        self,
        *,
        endpoint: str,
        payload: dict[str, Any],
        api_key: str | None,
        provider: str,
        expected_type: str,
        timeout_seconds: float | None,
    ) -> GeneratedMediaAsset:
        request = self._request_media_payload(
            endpoint=endpoint,
            payload=payload,
            api_key=api_key,
            provider=provider,
            expected_type=expected_type,
        )

        if timeout_seconds is None:
            return await request

        try:
            return await asyncio.wait_for(request, timeout=timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise AIServiceError(f"{provider} timed out after {timeout_seconds:.1f}s") from exc

    async def _try_providers(
        self,
        providers: list[MediaProviderRequest],
        payload: dict[str, Any],
        *,
        operation_label: str,
        expected_type: str,
        prior_errors: list[str] | None = None,
    ) -> GeneratedMediaAsset:
        errors: list[str] = list(prior_errors) if prior_errors else []
        if not providers and not errors:
            raise AIServiceError(f"{operation_label} failed: no providers configured")

        # Partition providers into those allowed by circuit breaker and those skipped
        allowed: list[MediaProviderRequest] = []
        skipped: list[MediaProviderRequest] = []
        for request in providers:
            breaker = self._circuit_breakers.get(request.provider)
            if breaker.allow_request():
                allowed.append(request)
            else:
                skipped.append(request)
                logger.warning(
                    "[%s] Skipping provider %s — circuit breaker open",
                    operation_label,
                    request.provider,
                )

        # If ALL providers are circuit-broken, fall back to the first one (degraded mode)
        if not allowed and skipped:
            logger.error(
                "[%s] All %d providers circuit-broken, attempting first provider in degraded mode",
                operation_label,
                len(skipped),
            )
            allowed = [skipped[0]]

        for request in allowed:
            breaker = self._circuit_breakers.get(request.provider)
            try:
                result = await self._request_media_payload_with_timeout(
                    endpoint=request.endpoint,
                    payload=payload,
                    api_key=request.api_key,
                    provider=request.provider,
                    expected_type=expected_type,
                    timeout_seconds=request.timeout_seconds,
                )
                breaker.record_success()
                return result
            except (
                AIServiceError,
                httpx.HTTPError,
                httpx.TimeoutException,
                ValueError,
                RuntimeError,
                OSError,
            ) as exc:
                breaker.record_failure()
                errors.append(f"{request.provider}: {exc}")
        raise AIServiceError(
            f"{operation_label} failed: {' | '.join(errors) or 'no providers configured'}"
        )

    async def generate_dialogue(
        self,
        *,
        text: str,
        shot_id: str,
        character_id: str,
        emotion: str | None,
        delivery_note: str | None,
        voice: str | None = None,
    ) -> GeneratedMediaAsset:
        errors: list[str] = []
        resolved_voice = voice or settings.AUDIO_TTS_VOICE

        if settings.ELEVENLABS_API_KEY and settings.ELEVENLABS_TTS_API_URL:
            try:
                return await self._generate_with_elevenlabs_tts(
                    text=text,
                    shot_id=shot_id,
                    character_id=character_id,
                    emotion=emotion,
                    delivery_note=delivery_note,
                    voice=resolved_voice,
                )
            except (AIServiceError, httpx.HTTPError, httpx.TimeoutException) as exc:
                errors.append(f"elevenlabs_tts: {exc}")

        payload = {
            "text": text,
            "voice": resolved_voice,
            "shot_id": shot_id,
            "character_id": character_id,
            "emotion": emotion,
            "delivery_note": delivery_note,
        }
        providers: list[MediaProviderRequest] = []
        if settings.AUDIO_TTS_API_URL:
            providers.append(
                MediaProviderRequest(
                    endpoint=settings.AUDIO_TTS_API_URL,
                    api_key=settings.AUDIO_TTS_API_KEY,
                    provider="tts_provider",
                    timeout_seconds=None,
                )
            )
        return await self._try_providers(
            providers,
            payload,
            operation_label="Dialogue generation",
            expected_type="audio",
            prior_errors=errors,
        )

    async def generate_music(
        self,
        *,
        genre: str | None,
        tempo_range: tuple[int, int] | None,
        emotional_arc: str | None,
        duration_seconds: float | None = None,
    ) -> GeneratedMediaAsset:
        # PRD #88: Clamp requested duration to 60-90s range so the music
        # provider generates a track long enough to cover the act's duration.
        # If no duration is supplied default to the minimum (60s).
        clamped_duration = max(60.0, min(90.0, float(duration_seconds or 60.0)))
        payload = {
            "genre": genre,
            "tempo_range": tempo_range,
            "emotional_arc": emotional_arc,
            "duration_seconds": clamped_duration,
        }
        providers: list[MediaProviderRequest] = []
        if settings.SUNO_API_URL and settings.SUNO_API_KEY:
            providers.append(
                MediaProviderRequest(
                    endpoint=settings.SUNO_API_URL,
                    api_key=settings.SUNO_API_KEY,
                    provider="suno",
                    timeout_seconds=None,
                )
            )
        if settings.AUDIO_MUSIC_API_URL:
            providers.append(
                MediaProviderRequest(
                    endpoint=settings.AUDIO_MUSIC_API_URL,
                    api_key=settings.AUDIO_MUSIC_API_KEY,
                    provider="music_provider",
                    timeout_seconds=None,
                )
            )
        return await self._try_providers(
            providers,
            payload,
            operation_label="Music generation",
            expected_type="audio",
        )

    async def generate_sfx(
        self,
        *,
        description: str,
        timing_offset: float,
        duration: float | None,
        volume: float,
        shot_id: str,
    ) -> GeneratedMediaAsset:
        payload = {
            "description": description,
            "timing_offset": timing_offset,
            "duration": duration,
            "volume": volume,
            "shot_id": shot_id,
        }
        providers: list[MediaProviderRequest] = []
        if settings.ELEVENLABS_API_KEY and settings.ELEVENLABS_SFX_API_URL:
            providers.append(
                MediaProviderRequest(
                    endpoint=settings.ELEVENLABS_SFX_API_URL,
                    api_key=settings.ELEVENLABS_API_KEY,
                    provider="elevenlabs_sfx",
                    timeout_seconds=None,
                )
            )
        if settings.AUDIO_SFX_API_URL:
            providers.append(
                MediaProviderRequest(
                    endpoint=settings.AUDIO_SFX_API_URL,
                    api_key=settings.AUDIO_SFX_API_KEY,
                    provider="sfx_provider",
                    timeout_seconds=None,
                )
            )
        return await self._try_providers(
            providers,
            payload,
            operation_label="SFX generation",
            expected_type="audio",
        )

    async def assemble_export(
        self,
        *,
        project_id: str,
        video_files: list[str],
        dialogue_files: list[str],
        music_files: list[str],
        sfx_files: list[str],
        color_lut: dict[str, Any] | None,
        resolution: str,
        fps: str,
        transition_style: str = "cut",
    ) -> GeneratedMediaAsset:
        errors: list[str] = []

        if settings.ASSEMBLY_USE_LOCAL_FFMPEG:
            try:
                return await self._assemble_locally(
                    project_id=project_id,
                    video_files=video_files,
                    dialogue_files=dialogue_files,
                    music_files=music_files,
                    sfx_files=sfx_files,
                    transition_style=transition_style,
                    resolution=resolution,
                    fps=fps,
                    color_lut=color_lut,
                )
            except (AIServiceError, OSError, ValueError) as exc:
                errors.append(f"local_ffmpeg: {exc}")

        payload = {
            "project_id": project_id,
            "video_files": video_files,
            "dialogue_files": dialogue_files,
            "music_files": music_files,
            "sfx_files": sfx_files,
            "color_lut": color_lut,
            "resolution": resolution,
            "fps": fps,
            "transition_style": transition_style,
        }
        providers: list[MediaProviderRequest] = []
        if settings.ASSEMBLY_API_URL:
            providers.append(
                MediaProviderRequest(
                    endpoint=settings.ASSEMBLY_API_URL,
                    api_key=settings.ASSEMBLY_API_KEY,
                    provider="assembly_provider",
                    timeout_seconds=None,
                )
            )
        return await self._try_providers(
            providers,
            payload,
            operation_label="Assembly",
            expected_type="video",
            prior_errors=errors,
        )

    async def process_export_stage(
        self,
        *,
        project_id: str,
        source_file: str,
        stage: str,
        options: dict[str, Any] | None = None,
    ) -> GeneratedMediaAsset:
        errors: list[str] = []
        opts = options or {}

        if settings.ASSEMBLY_USE_LOCAL_FFMPEG:
            try:
                return await self._process_export_stage_locally(
                    project_id=project_id,
                    source_file=source_file,
                    stage=stage,
                    options=opts,
                )
            except (AIServiceError, OSError, ValueError) as exc:
                errors.append(f"local_ffmpeg: {exc}")

        payload = {
            "project_id": project_id,
            "source_file": source_file,
            "stage": stage,
            "options": opts,
        }
        providers: list[MediaProviderRequest] = []
        if settings.ASSEMBLY_API_URL:
            providers.append(
                MediaProviderRequest(
                    endpoint=settings.ASSEMBLY_API_URL,
                    api_key=settings.ASSEMBLY_API_KEY,
                    provider="assembly_provider",
                    timeout_seconds=None,
                )
            )
        return await self._try_providers(
            providers,
            payload,
            operation_label=f"Export stage `{stage}`",
            expected_type="video",
            prior_errors=errors,
        )

    async def _generate_with_elevenlabs_tts(
        self,
        *,
        text: str,
        shot_id: str,
        character_id: str,
        emotion: str | None,
        delivery_note: str | None,
        voice: str | None = None,
    ) -> GeneratedMediaAsset:
        # PRD #84: Reuse cached voice ID per character for consistent voice
        # across all dialogue lines for the same character.
        voice_id = self._character_voice_cache.get(character_id)
        if not voice_id:
            voice_id = voice or settings.ELEVENLABS_VOICE_ID or settings.AUDIO_TTS_VOICE
            if not voice_id:
                raise AIServiceError("ELEVENLABS_VOICE_ID or AUDIO_TTS_VOICE must be configured")
            # Cache the voice ID for this character so subsequent lines reuse it
            self._character_voice_cache[character_id] = voice_id

        endpoint = settings.ELEVENLABS_TTS_API_URL.format(voice_id=voice_id)
        headers = {
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
            "xi-api-key": settings.ELEVENLABS_API_KEY,
        }
        payload = {
            "text": text,
            "model_id": settings.ELEVENLABS_MODEL_ID,
            "voice_settings": {
                "stability": 0.4,
                "similarity_boost": 0.75,
                "style": 0.3,
            },
            "metadata": {
                "shot_id": shot_id,
                "character_id": character_id,
                "emotion": emotion,
                "delivery_note": delivery_note,
            },
        }

        response = await self._client.post(endpoint, json=payload, headers=headers)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:500]
            raise AIServiceError(f"ElevenLabs request failed: {detail}") from exc

        return GeneratedMediaAsset(
            bytes_data=response.content,
            extension="mp3",
            provider="elevenlabs",
            metadata={"voice_id": voice_id, "model_id": settings.ELEVENLABS_MODEL_ID},
        )

    async def _assemble_locally(
        self,
        *,
        project_id: str,
        video_files: list[str],
        dialogue_files: list[str],
        music_files: list[str],
        sfx_files: list[str],
        transition_style: str,
        resolution: str,
        fps: str,
        color_lut: dict[str, Any] | None,
    ) -> GeneratedMediaAsset:
        ffmpeg_bin = settings.ASSEMBLY_FFMPEG_BIN
        if not shutil.which(ffmpeg_bin):
            raise AIServiceError(f"FFmpeg binary not found: {ffmpeg_bin}")

        video_paths = self._resolve_existing_media_paths(video_files)
        if not video_paths:
            raise AIServiceError("No local video clips available for assembly")

        dialogue_paths = self._resolve_existing_media_paths(dialogue_files)
        music_paths = self._resolve_existing_media_paths(music_files)
        sfx_paths = self._resolve_existing_media_paths(sfx_files)

        project_tmp = self._storage_root / "projects" / project_id / "tmp"
        project_tmp.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(dir=project_tmp) as temp_dir:
            temp = Path(temp_dir)
            assembled_video = temp / "assembled_video.mp4"
            mixed_video = temp / "mixed_video.mp4"
            graded_video = temp / "graded_video.mp4"
            final_video = temp / "final_video.mp4"

            await self._assemble_video_track(video_paths, assembled_video, transition_style)
            await self._mix_audio_tracks(
                assembled_video,
                dialogue_paths,
                music_paths,
                sfx_paths,
                mixed_video,
            )
            await self._apply_local_color_grade(mixed_video, graded_video, color_lut or {})
            await self._apply_export_profile(
                graded_video,
                final_video,
                {
                    "resolution": resolution,
                    "fps": fps,
                    "format": "mp4",
                },
            )

            return GeneratedMediaAsset(
                bytes_data=await self._read_file_chunks(final_video),
                extension="mp4",
                provider="ffmpeg",
                metadata={
                    "transition_style": transition_style,
                    "dialogue_tracks": len(dialogue_paths),
                    "music_tracks": len(music_paths),
                    "sfx_tracks": len(sfx_paths),
                },
            )

    async def _process_export_stage_locally(
        self,
        *,
        project_id: str,
        source_file: str,
        stage: str,
        options: dict[str, Any],
    ) -> GeneratedMediaAsset:
        ffmpeg_bin = settings.ASSEMBLY_FFMPEG_BIN
        if not shutil.which(ffmpeg_bin):
            raise AIServiceError(f"FFmpeg binary not found: {ffmpeg_bin}")

        source_path = self._resolve_local_media_path(source_file)
        if not source_path.exists():
            raise AIServiceError(f"Source file not found: {source_file}")

        project_tmp = self._storage_root / "projects" / project_id / "tmp"
        project_tmp.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(dir=project_tmp) as temp_dir:
            temp = Path(temp_dir)
            output = temp / "stage_output.mp4"

            if stage == "color_grading":
                await self._apply_local_color_grade(source_path, output, options.get("lut") or {})
            elif stage == "final_export":
                profile = dict(options)
                await self._apply_export_profile(source_path, output, profile)
                format_value = str(profile.get("format") or "mp4")
                if format_value != "mp4":
                    converted = output.with_suffix(f".{format_value}")
                    output.rename(converted)
                    output = converted
            else:
                raise AIServiceError(f"Unsupported local export stage: {stage}")

            return GeneratedMediaAsset(
                bytes_data=await self._read_file_chunks(output),
                extension=output.suffix.lstrip("."),
                provider="ffmpeg",
                metadata={"stage": stage, "options": options},
            )

    async def _assemble_video_track(
        self,
        video_paths: list[Path],
        output_path: Path,
        transition_style: str,
    ) -> None:
        if len(video_paths) == 1:
            await self._run_command(
                [
                    settings.ASSEMBLY_FFMPEG_BIN,
                    "-y",
                    "-i",
                    str(video_paths[0]),
                    "-an",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    str(output_path),
                ],
                "single-clip assembly",
            )
            return

        lowered_style = transition_style.lower()
        # For 30+ clips, skip xfade entirely and use the concat demuxer to
        # avoid building a massive FFmpeg filtergraph string that can hit OS
        # argument-length limits.
        _XFIDE_CLIP_LIMIT = 30
        if (
            lowered_style in {"dissolve", "fade", "crossfade"}
            and len(video_paths) < _XFIDE_CLIP_LIMIT
        ):
            try:
                await self._assemble_with_xfade(video_paths, output_path, lowered_style)
                return
            except (AIServiceError, OSError) as _xfade_err:
                logger.debug("xfade assembly failed, falling back to concat: %s", _xfade_err)
        elif lowered_style in {"dissolve", "fade", "crossfade"}:
            logger.info(
                "Too many clips (%d) for xfade, using concat demuxer instead",
                len(video_paths),
            )

        list_file = output_path.with_suffix(".txt")
        await asyncio.to_thread(list_file.write_text, format_concat_demuxer_list(video_paths))

        await self._run_command(
            [
                settings.ASSEMBLY_FFMPEG_BIN,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_file),
                "-an",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(output_path),
            ],
            "concat assembly",
        )

    async def _assemble_with_xfade(
        self,
        video_paths: list[Path],
        output_path: Path,
        transition_style: str,
    ) -> None:
        # Normalize all input clips to a consistent resolution/fps so xfade
        # doesn't fail due to mismatched streams from varied Veo 3 outputs.
        normalized_paths = await self._normalize_clips(video_paths, output_path.parent)

        durations = [await self._probe_duration(path) for path in normalized_paths]
        duration = float(settings.ASSEMBLY_TRANSITION_DURATION)

        for clip_duration in durations:
            if clip_duration <= duration + 0.1:
                raise AIServiceError("Clip duration too short for transition")

        command = [settings.ASSEMBLY_FFMPEG_BIN, "-y"]
        for path in normalized_paths:
            command.extend(["-i", str(path)])

        filters = build_xfade_filter_chain(
            durations=durations,
            transition_style=transition_style,
            transition_duration=duration,
        )

        # Issue 52: write the filtergraph to a temp file and use
        # -filter_complex_script to avoid OS command-line length limits that
        # arise with 30+ shots producing a very long filtergraph string.
        script_path = output_path.with_suffix(".filtergraph")
        await asyncio.to_thread(script_path.write_text, ";".join(filters), "utf-8")

        command.extend(
            [
                "-filter_complex_script",
                str(script_path),
                "-map",
                "[vout]",
                "-an",
                "-c:v",
                "libx264",
                str(output_path),
            ]
        )

        try:
            await self._run_command(command, "xfade assembly")
        finally:
            script_path.unlink(missing_ok=True)

    async def _normalize_clips(
        self,
        video_paths: list[Path],
        work_dir: Path,
    ) -> list[Path]:
        """Pre-process clips to a uniform resolution (1920x1080) and 24 fps.

        This is necessary before xfade which requires identical stream
        parameters across all inputs.  Veo 3 outputs can vary in resolution
        and frame-rate.
        """
        target_w, target_h = 1920, 1080
        target_fps = 24
        normalized: list[Path] = []
        for idx, path in enumerate(video_paths):
            out_path = work_dir / f"_normalized_{idx:04d}.mp4"
            await self._run_command(
                [
                    settings.ASSEMBLY_FFMPEG_BIN,
                    "-y",
                    "-i",
                    str(path),
                    "-vf",
                    (
                        f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,"
                        f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2,setsar=1"
                    ),
                    "-r",
                    str(target_fps),
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-an",
                    str(out_path),
                ],
                f"normalize clip {idx}",
            )
            normalized.append(out_path)
        return normalized

    async def _mix_audio_tracks(
        self,
        video_path: Path,
        dialogue_paths: list[Path],
        music_paths: list[Path],
        sfx_paths: list[Path],
        output_path: Path,
    ) -> None:
        if not dialogue_paths and not music_paths and not sfx_paths:
            await self._run_command(
                [
                    settings.ASSEMBLY_FFMPEG_BIN,
                    "-y",
                    "-i",
                    str(video_path),
                    "-c:v",
                    "copy",
                    "-an",
                    str(output_path),
                ],
                "video-only mix",
            )
            return

        command = [settings.ASSEMBLY_FFMPEG_BIN, "-y", "-i", str(video_path)]
        all_audio = dialogue_paths + music_paths + sfx_paths
        for path in all_audio:
            command.extend(["-i", str(path)])

        try:
            filters, output_label = build_audio_mix_filters(
                dialogue_count=len(dialogue_paths),
                music_count=len(music_paths),
                sfx_count=len(sfx_paths),
                duck_threshold=float(settings.ASSEMBLY_MUSIC_DUCK_THRESHOLD),
                duck_ratio=float(settings.ASSEMBLY_MUSIC_DUCK_RATIO),
            )
        except ValueError as exc:
            raise AIServiceError("No valid audio streams available for mix") from exc

        command.extend(
            [
                "-filter_complex",
                ";".join(filters),
                "-map",
                "0:v",
                "-map",
                output_label,
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-shortest",
                str(output_path),
            ]
        )

        await self._run_command(command, "audio mix")

    async def _apply_local_color_grade(
        self,
        source: Path,
        output: Path,
        lut: dict[str, Any],
    ) -> None:
        # Check for a .cube LUT file path in the lut dictionary
        lut_file = lut.get("lut_file") or lut.get("cube_lut_path")
        if lut_file:
            lut_path = Path(lut_file)
            if lut_path.is_file() and lut_path.suffix.lower() == ".cube":
                logger.info("Applying .cube LUT file: %s", lut_path)
                await self._run_command(
                    [
                        settings.ASSEMBLY_FFMPEG_BIN,
                        "-y",
                        "-i",
                        str(source),
                        "-vf",
                        f"lut3d={lut_path}",
                        "-c:v",
                        "libx264",
                        "-c:a",
                        "copy",
                        str(output),
                    ],
                    "color grading (LUT)",
                )
                return
            logger.warning(
                "LUT file specified but not found or not .cube: %s -- falling back to basic adjustment",
                lut_file,
            )

        # Fallback: basic contrast/saturation/temperature adjustment
        contrast = self._map_contrast(lut.get("contrast"))
        saturation = self._map_saturation(lut.get("saturation"))
        temp_r, temp_b = self._map_temperature(lut.get("temperature"))

        await self._run_command(
            [
                settings.ASSEMBLY_FFMPEG_BIN,
                "-y",
                "-i",
                str(source),
                "-vf",
                build_color_grade_filter(
                    contrast=contrast,
                    saturation=saturation,
                    temp_r=temp_r,
                    temp_b=temp_b,
                ),
                "-c:v",
                "libx264",
                "-c:a",
                "copy",
                str(output),
            ],
            "color grading",
        )

    async def _apply_export_profile(
        self,
        source: Path,
        output: Path,
        profile: dict[str, Any],
    ) -> None:
        preset = self._resolve_export_profile(str(profile.get("profile") or "web_1080p"))
        format_value = str(profile.get("format") or preset["format"])
        fps = str(profile.get("fps") or preset["fps"])
        resolution = str(profile.get("resolution") or preset["resolution"])

        width, height = self._resolve_resolution(resolution)
        video_codec = preset["video_codec"]
        audio_codec = preset["audio_codec"]
        target = output.with_suffix(f".{format_value}")

        command = [
            settings.ASSEMBLY_FFMPEG_BIN,
            "-y",
            "-i",
            str(source),
            "-vf",
            (
                f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"
            ),
            "-r",
            fps,
            "-c:v",
            video_codec,
            "-c:a",
            audio_codec,
        ]

        if "video_bitrate" in preset:
            command.extend(["-b:v", str(preset["video_bitrate"])])

        command.append(str(target))
        await self._run_command(command, "final export")

        if target != output:
            output.unlink(missing_ok=True)
            target.replace(output)

    def _resolve_export_profile(self, profile_name: str) -> dict[str, str]:
        return resolve_export_profile(profile_name)

    @staticmethod
    def _resolve_resolution(value: str) -> tuple[int, int]:
        return resolve_resolution(value)

    async def _probe_duration(self, media_path: Path) -> float:
        ffprobe_bin = settings.ASSEMBLY_FFPROBE_BIN
        if not shutil.which(ffprobe_bin):
            raise AIServiceError(f"FFprobe binary not found: {ffprobe_bin}")

        process = await asyncio.create_subprocess_exec(
            ffprobe_bin,
            "-v",
            "quiet",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            raise AIServiceError(f"FFprobe failed: {stderr.decode().strip()[:500]}")
        output = stdout.decode().strip()
        # Guard against multi-line or noisy output -- take the last line that
        # looks like a number.  ffprobe with -v quiet should produce a single
        # float, but some builds emit extra blank lines or warnings despite
        # the quiet flag.
        for line in reversed(output.splitlines()):
            line = line.strip()
            if not line:
                continue
            try:
                return float(line)
            except ValueError:
                break
        raise AIServiceError(f"FFprobe returned unparseable duration: {output[:200]!r}")

    async def _run_command(self, command: list[str], context: str) -> None:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            output = stderr.decode().strip() or stdout.decode().strip()
            raise AIServiceError(f"FFmpeg {context} failed: {output[:500]}")

    async def _request_media_payload(
        self,
        *,
        endpoint: str,
        payload: dict[str, Any],
        api_key: str | None,
        provider: str,
        expected_type: str,
    ) -> GeneratedMediaAsset:
        data = await self._post_json(endpoint, payload, api_key)
        asset = self._decode_media_payload(data, expected_type=expected_type)
        if not asset.provider:
            asset.provider = provider
        metadata = dict(asset.metadata)
        metadata.setdefault("provider", provider)
        asset.metadata = metadata
        return asset

    async def _post_json(
        self,
        endpoint: str,
        payload: dict[str, Any],
        api_key: str | None,
    ) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        response = await self._client.post(endpoint, json=payload, headers=headers)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:500]
            raise AIServiceError(f"Provider request failed: {detail}") from exc

        data = response.json()
        if not isinstance(data, dict):
            raise AIServiceError("Provider returned an invalid response shape")
        return data

    @staticmethod
    def _decode_media_payload(data: dict[str, Any], expected_type: str) -> GeneratedMediaAsset:
        base64_payload = data.get("base64") or data.get("media_base64")
        if not isinstance(base64_payload, str) or not base64_payload:
            raise AIServiceError("Provider response missing `base64` payload")

        extension = str(data.get("extension") or ("mp4" if expected_type == "video" else "mp3"))
        provider = str(data.get("provider") or "external")
        raw_metadata = data.get("metadata")
        metadata: dict[str, Any] = (
            {str(key): value for key, value in raw_metadata.items()}
            if isinstance(raw_metadata, dict)
            else {}
        )

        try:
            bytes_data = base64.b64decode(base64_payload)
        except Exception as exc:
            raise AIServiceError("Invalid base64 media payload from provider") from exc

        return GeneratedMediaAsset(
            bytes_data=bytes_data,
            extension=extension,
            provider=provider,
            metadata=metadata,
        )

    @staticmethod
    def _map_contrast(value: Any) -> float:
        return map_contrast(value)

    @staticmethod
    def _map_saturation(value: Any) -> float:
        return map_saturation(value)

    @staticmethod
    def _map_temperature(value: Any) -> tuple[float, float]:
        return map_temperature(value)

    @staticmethod
    async def _read_file_chunks(path: Path, chunk_size: int = 1024 * 1024) -> bytes:
        """Read a file in chunks to avoid loading the entire contents into RAM at once."""

        def _read() -> bytes:
            buf = bytearray()
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    buf.extend(chunk)
            return bytes(buf)

        return await asyncio.to_thread(_read)

    def _resolve_existing_media_paths(self, paths: list[str]) -> list[Path]:
        resolved: list[Path] = []
        for raw in paths:
            if not raw:
                continue
            if raw.startswith("http://") or raw.startswith("https://"):
                continue
            candidate = self._resolve_local_media_path(raw)
            if candidate.exists() and candidate.is_file():
                resolved.append(candidate)
        return resolved

    def _resolve_local_media_path(self, path_value: str) -> Path:
        candidate = Path(path_value)
        if candidate.is_absolute():
            return candidate
        storage_candidate = (self._storage_root / candidate).resolve()
        if storage_candidate.exists():
            return storage_candidate
        return (Path.cwd() / candidate).resolve()


def resolve_local_media_path(storage_root: Path, relative_path: str) -> Path:
    return (storage_root / relative_path).resolve()
