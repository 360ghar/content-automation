from __future__ import annotations

import asyncio
import base64
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.core.exceptions import AIServiceError


@dataclass
class GeneratedMediaAsset:
    bytes_data: bytes
    extension: str
    provider: str
    metadata: dict[str, Any]


class MediaPipelineService:
    def __init__(self):
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(240.0))
        self._storage_root = self._resolve_storage_root()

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
    ) -> GeneratedMediaAsset:
        errors: list[str] = []
        payload = {
            "model": settings.VIDEO_PROVIDER_MODEL,
            "prompt": prompt,
            "duration_seconds": duration_seconds,
            "start_frame_url": start_frame_url,
            "shot_id": shot_id,
        }

        if settings.VEO3_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.VEO3_API_URL,
                    payload=payload,
                    api_key=settings.VEO3_API_KEY,
                    provider="veo3",
                    expected_type="video",
                )
            except Exception as exc:
                errors.append(f"veo3: {exc}")

        if settings.VIDEO_PROVIDER_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.VIDEO_PROVIDER_API_URL,
                    payload=payload,
                    api_key=settings.VIDEO_PROVIDER_API_KEY,
                    provider="video_provider",
                    expected_type="video",
                )
            except Exception as exc:
                errors.append(f"video_provider: {exc}")

        if settings.VIDEO_PROVIDER_FALLBACK_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.VIDEO_PROVIDER_FALLBACK_API_URL,
                    payload=payload,
                    api_key=settings.VIDEO_PROVIDER_FALLBACK_API_KEY,
                    provider="video_provider_fallback",
                    expected_type="video",
                )
            except Exception as exc:
                errors.append(f"video_provider_fallback: {exc}")

        message = " | ".join(errors) or "no providers configured"
        raise AIServiceError(f"Video generation failed: {message}")

    async def generate_dialogue(
        self,
        *,
        text: str,
        shot_id: str,
        character_id: str,
        emotion: str | None,
        delivery_note: str | None,
    ) -> GeneratedMediaAsset:
        errors: list[str] = []

        if settings.ELEVENLABS_API_KEY and settings.ELEVENLABS_TTS_API_URL:
            try:
                return await self._generate_with_elevenlabs_tts(
                    text=text,
                    shot_id=shot_id,
                    character_id=character_id,
                    emotion=emotion,
                    delivery_note=delivery_note,
                )
            except Exception as exc:
                errors.append(f"elevenlabs_tts: {exc}")

        if settings.AUDIO_TTS_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.AUDIO_TTS_API_URL,
                    payload={
                        "text": text,
                        "voice": settings.AUDIO_TTS_VOICE,
                        "shot_id": shot_id,
                        "character_id": character_id,
                        "emotion": emotion,
                        "delivery_note": delivery_note,
                    },
                    api_key=settings.AUDIO_TTS_API_KEY,
                    provider="tts_provider",
                    expected_type="audio",
                )
            except Exception as exc:
                errors.append(f"tts_provider: {exc}")

        raise AIServiceError(
            f"Dialogue generation failed: {' | '.join(errors) or 'no providers configured'}"
        )

    async def generate_music(
        self,
        *,
        genre: str | None,
        tempo_range: tuple[int, int] | None,
        emotional_arc: str | None,
    ) -> GeneratedMediaAsset:
        errors: list[str] = []
        payload = {
            "genre": genre,
            "tempo_range": tempo_range,
            "emotional_arc": emotional_arc,
        }

        if settings.SUNO_API_URL and settings.SUNO_API_KEY:
            try:
                return await self._request_media_payload(
                    endpoint=settings.SUNO_API_URL,
                    payload=payload,
                    api_key=settings.SUNO_API_KEY,
                    provider="suno",
                    expected_type="audio",
                )
            except Exception as exc:
                errors.append(f"suno: {exc}")

        if settings.AUDIO_MUSIC_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.AUDIO_MUSIC_API_URL,
                    payload=payload,
                    api_key=settings.AUDIO_MUSIC_API_KEY,
                    provider="music_provider",
                    expected_type="audio",
                )
            except Exception as exc:
                errors.append(f"music_provider: {exc}")

        message = " | ".join(errors) or "no providers configured"
        raise AIServiceError(f"Music generation failed: {message}")

    async def generate_sfx(
        self,
        *,
        description: str,
        timing_offset: float,
        duration: float | None,
        volume: float,
        shot_id: str,
    ) -> GeneratedMediaAsset:
        errors: list[str] = []
        payload = {
            "description": description,
            "timing_offset": timing_offset,
            "duration": duration,
            "volume": volume,
            "shot_id": shot_id,
        }

        if settings.ELEVENLABS_API_KEY and settings.ELEVENLABS_SFX_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.ELEVENLABS_SFX_API_URL,
                    payload=payload,
                    api_key=settings.ELEVENLABS_API_KEY,
                    provider="elevenlabs_sfx",
                    expected_type="audio",
                )
            except Exception as exc:
                errors.append(f"elevenlabs_sfx: {exc}")

        if settings.AUDIO_SFX_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.AUDIO_SFX_API_URL,
                    payload=payload,
                    api_key=settings.AUDIO_SFX_API_KEY,
                    provider="sfx_provider",
                    expected_type="audio",
                )
            except Exception as exc:
                errors.append(f"sfx_provider: {exc}")

        message = " | ".join(errors) or "no providers configured"
        raise AIServiceError(f"SFX generation failed: {message}")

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
            except Exception as exc:
                errors.append(f"local_ffmpeg: {exc}")

        if settings.ASSEMBLY_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.ASSEMBLY_API_URL,
                    payload={
                        "project_id": project_id,
                        "video_files": video_files,
                        "dialogue_files": dialogue_files,
                        "music_files": music_files,
                        "sfx_files": sfx_files,
                        "color_lut": color_lut,
                        "resolution": resolution,
                        "fps": fps,
                        "transition_style": transition_style,
                    },
                    api_key=settings.ASSEMBLY_API_KEY,
                    provider="assembly_provider",
                    expected_type="video",
                )
            except Exception as exc:
                errors.append(f"assembly_provider: {exc}")

        message = " | ".join(errors) or "no providers configured"
        raise AIServiceError(f"Assembly failed: {message}")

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
            except Exception as exc:
                errors.append(f"local_ffmpeg: {exc}")

        if settings.ASSEMBLY_API_URL:
            try:
                return await self._request_media_payload(
                    endpoint=settings.ASSEMBLY_API_URL,
                    payload={
                        "project_id": project_id,
                        "source_file": source_file,
                        "stage": stage,
                        "options": opts,
                    },
                    api_key=settings.ASSEMBLY_API_KEY,
                    provider="assembly_provider",
                    expected_type="video",
                )
            except Exception as exc:
                errors.append(f"assembly_provider: {exc}")

        raise AIServiceError(
            f"Export stage `{stage}` failed: {' | '.join(errors) or 'no providers configured'}"
        )

    async def _generate_with_elevenlabs_tts(
        self,
        *,
        text: str,
        shot_id: str,
        character_id: str,
        emotion: str | None,
        delivery_note: str | None,
    ) -> GeneratedMediaAsset:
        voice_id = settings.ELEVENLABS_VOICE_ID or settings.AUDIO_TTS_VOICE
        if not voice_id:
            raise AIServiceError("ELEVENLABS_VOICE_ID or AUDIO_TTS_VOICE must be configured")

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
                bytes_data=final_video.read_bytes(),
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
                bytes_data=output.read_bytes(),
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
        if lowered_style in {"dissolve", "fade", "crossfade"}:
            try:
                await self._assemble_with_xfade(video_paths, output_path, lowered_style)
                return
            except Exception:
                pass

        list_file = output_path.with_suffix(".txt")
        lines: list[str] = []
        for path in video_paths:
            safe_path = str(path).replace("'", "'\\''")
            lines.append(f"file '{safe_path}'")
        list_file.write_text("\n".join(lines))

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
        durations = [await self._probe_duration(path) for path in video_paths]
        duration = float(settings.ASSEMBLY_TRANSITION_DURATION)

        for clip_duration in durations:
            if clip_duration <= duration + 0.1:
                raise AIServiceError("Clip duration too short for transition")

        command = [settings.ASSEMBLY_FFMPEG_BIN, "-y"]
        for path in video_paths:
            command.extend(["-i", str(path)])

        transition_name = "dissolve" if transition_style == "crossfade" else transition_style
        filters: list[str] = []
        previous = "[0:v]"
        elapsed = durations[0]

        for index in range(1, len(video_paths)):
            output = f"v{index}"
            offset = max(elapsed - duration, 0.0)
            filters.append(
                f"{previous}[{index}:v]xfade=transition={transition_name}:"
                f"duration={duration}:offset={offset}[{output}]"
            )
            previous = f"[{output}]"
            elapsed = elapsed + durations[index] - duration

        filters.append(f"{previous}format=yuv420p[vout]")

        command.extend(
            [
                "-filter_complex",
                ";".join(filters),
                "-map",
                "[vout]",
                "-an",
                "-c:v",
                "libx264",
                str(output_path),
            ]
        )

        await self._run_command(command, "xfade assembly")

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

        filters: list[str] = []
        index = 1

        def mix_group(paths: list[Path], label: str) -> str | None:
            nonlocal index
            if not paths:
                return None
            refs = "".join(f"[{idx}:a]" for idx in range(index, index + len(paths)))
            index += len(paths)
            filters.append(f"{refs}amix=inputs={len(paths)}:normalize=0[{label}]")
            return label

        dialogue_label = mix_group(dialogue_paths, "dlg")
        music_label = mix_group(music_paths, "mus")
        sfx_label = mix_group(sfx_paths, "sfx")

        if dialogue_label and music_label:
            threshold = float(settings.ASSEMBLY_MUSIC_DUCK_THRESHOLD)
            ratio = float(settings.ASSEMBLY_MUSIC_DUCK_RATIO)
            filters.append(
                f"[{music_label}][{dialogue_label}]sidechaincompress=threshold={threshold}:"
                f"ratio={ratio}:attack=20:release=400[musd]"
            )
            music_label = "musd"

        final_inputs = [
            f"[{label}]" for label in [dialogue_label, music_label, sfx_label] if label is not None
        ]
        if not final_inputs:
            raise AIServiceError("No valid audio streams available for mix")

        if len(final_inputs) == 1:
            filters.append(f"{final_inputs[0]}anull[aout]")
        else:
            filters.append(
                f"{''.join(final_inputs)}amix=inputs={len(final_inputs)}:"
                "normalize=0:dropout_transition=2[aout]"
            )

        command.extend(
            [
                "-filter_complex",
                ";".join(filters),
                "-map",
                "0:v",
                "-map",
                "[aout]",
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
        contrast = self._map_contrast(lut.get("contrast"))
        saturation = self._map_saturation(lut.get("saturation"))
        temp_r, temp_b = self._map_temperature(lut.get("temperature"))

        filters = [f"eq=contrast={contrast}:saturation={saturation}"]
        if temp_r != 0.0 or temp_b != 0.0:
            filters.append(f"colorbalance=rs={temp_r}:bs={temp_b}")

        await self._run_command(
            [
                settings.ASSEMBLY_FFMPEG_BIN,
                "-y",
                "-i",
                str(source),
                "-vf",
                ",".join(filters),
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
        profiles: dict[str, dict[str, str]] = {
            "web_1080p": {
                "format": "mp4",
                "fps": "24",
                "resolution": "1080p",
                "video_codec": "libx264",
                "audio_codec": "aac",
                "video_bitrate": "6M",
            },
            "social_vertical": {
                "format": "mp4",
                "fps": "30",
                "resolution": "1080x1920",
                "video_codec": "libx264",
                "audio_codec": "aac",
                "video_bitrate": "8M",
            },
            "cinema_4k": {
                "format": "mp4",
                "fps": "24",
                "resolution": "4k",
                "video_codec": "libx264",
                "audio_codec": "aac",
                "video_bitrate": "18M",
            },
            "archive_prores": {
                "format": "mov",
                "fps": "24",
                "resolution": "4k",
                "video_codec": "prores_ks",
                "audio_codec": "pcm_s16le",
            },
        }
        return profiles.get(profile_name, profiles["web_1080p"])

    @staticmethod
    def _resolve_resolution(value: str) -> tuple[int, int]:
        map_ = {
            "720p": (1280, 720),
            "1080p": (1920, 1080),
            "1440p": (2560, 1440),
            "4k": (3840, 2160),
            "1080x1920": (1080, 1920),
            "1920x1080": (1920, 1080),
            "3840x2160": (3840, 2160),
        }
        lower = value.lower()
        if lower in map_:
            return map_[lower]
        if "x" in lower:
            width, height = lower.split("x", 1)
            if width.isdigit() and height.isdigit():
                return int(width), int(height)
        return 1920, 1080

    async def _probe_duration(self, media_path: Path) -> float:
        ffprobe_bin = settings.ASSEMBLY_FFPROBE_BIN
        if not shutil.which(ffprobe_bin):
            raise AIServiceError(f"FFprobe binary not found: {ffprobe_bin}")

        process = await asyncio.create_subprocess_exec(
            ffprobe_bin,
            "-v",
            "error",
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
        return float(output)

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
        if isinstance(value, (int, float)):
            return float(value)
        mapping = {"low": 0.9, "medium": 1.0, "high": 1.15}
        return mapping.get(str(value).lower(), 1.0)

    @staticmethod
    def _map_saturation(value: Any) -> float:
        if isinstance(value, (int, float)):
            return float(value)
        mapping = {"low": 0.9, "medium": 1.0, "high": 1.2}
        return mapping.get(str(value).lower(), 1.0)

    @staticmethod
    def _map_temperature(value: Any) -> tuple[float, float]:
        value_str = str(value).lower()
        if value_str in {"warm", "hot"}:
            return 0.04, -0.03
        if value_str in {"cool", "cold"}:
            return -0.03, 0.04
        return 0.0, 0.0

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

    @staticmethod
    def _resolve_storage_root() -> Path:
        root = Path(settings.STORAGE_PATH).expanduser()
        if not root.is_absolute():
            root = (Path.cwd() / root).resolve()
        root.mkdir(parents=True, exist_ok=True)
        return root


def resolve_local_media_path(storage_root: Path, relative_path: str) -> Path:
    return (storage_root / relative_path).resolve()
