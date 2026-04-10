from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MediaProviderRequest:
    endpoint: str
    api_key: str | None
    provider: str
    timeout_seconds: float | None


def build_video_provider_requests(
    *,
    veo3_url: str | None,
    veo3_api_key: str | None,
    primary_url: str | None,
    primary_api_key: str | None,
    fallback_url: str | None,
    fallback_api_key: str | None,
    failover_timeout_seconds: float,
) -> list[MediaProviderRequest]:
    configured: list[tuple[str, str | None, str]] = []

    if veo3_url:
        configured.append((veo3_url, veo3_api_key, "veo3"))
    if primary_url:
        configured.append((primary_url, primary_api_key, "video_provider"))
    if fallback_url:
        configured.append((fallback_url, fallback_api_key, "video_provider_fallback"))

    requests: list[MediaProviderRequest] = []
    for index, (endpoint, api_key, provider) in enumerate(configured):
        timeout_seconds = failover_timeout_seconds if index < len(configured) - 1 else None
        requests.append(
            MediaProviderRequest(
                endpoint=endpoint,
                api_key=api_key,
                provider=provider,
                timeout_seconds=timeout_seconds,
            )
        )
    return requests


def format_concat_demuxer_list(paths: list[Path]) -> str:
    lines: list[str] = []
    for path in paths:
        path_str = str(path)
        # Strip characters that could break the line-delimited concat format
        # or inject additional FFmpeg directives.
        path_str = path_str.replace("\n", "").replace("\r", "")
        safe_path = path_str.replace("'", "'\\''")
        lines.append(f"file '{safe_path}'")
    return "\n".join(lines)


def build_xfade_filter_chain(
    *,
    durations: list[float],
    transition_style: str,
    transition_duration: float,
) -> list[str]:
    transition_name = "dissolve" if transition_style == "crossfade" else transition_style
    filters: list[str] = []
    previous = "[0:v]"
    elapsed = durations[0]

    for index in range(1, len(durations)):
        output = f"v{index}"
        offset = max(elapsed - transition_duration, 0.0)
        filters.append(
            f"{previous}[{index}:v]xfade=transition={transition_name}:"
            f"duration={transition_duration}:offset={offset}[{output}]"
        )
        previous = f"[{output}]"
        elapsed = elapsed + durations[index] - transition_duration

    filters.append(f"{previous}format=yuv420p[vout]")
    return filters


def build_audio_mix_filters(
    *,
    dialogue_count: int,
    music_count: int,
    sfx_count: int,
    duck_threshold: float,
    duck_ratio: float,
) -> tuple[list[str], str]:
    filters: list[str] = []
    next_index = 1

    def mix_group(count: int, label: str) -> str | None:
        nonlocal next_index
        if count <= 0:
            return None
        refs = "".join(f"[{idx}:a]" for idx in range(next_index, next_index + count))
        next_index += count
        filters.append(f"{refs}amix=inputs={count}:normalize=0[{label}]")
        return label

    dialogue_label = mix_group(dialogue_count, "dlg")
    music_label = mix_group(music_count, "mus")
    sfx_label = mix_group(sfx_count, "sfx")

    if dialogue_label and music_label:
        # Audio ducking: sidechaincompress uses the dialogue stream as the
        # sidechain signal to detect when speech is present and automatically
        # compresses the music.  attack=20ms provides a fast response to
        # dialogue onset; release=400ms gives a smooth fade-back to full volume.
        filters.append(
            f"[{music_label}][{dialogue_label}]sidechaincompress="
            f"threshold={duck_threshold}:ratio={duck_ratio}:"
            f"attack=20:release=400[musd]"
        )
        music_label = "musd"

    final_inputs = [
        f"[{label}]" for label in (dialogue_label, music_label, sfx_label) if label is not None
    ]
    if not final_inputs:
        raise ValueError("At least one audio input is required to build an audio mix filter")

    if len(final_inputs) == 1:
        filters.append(f"{final_inputs[0]}anull[aout]")
    else:
        filters.append(
            f"{''.join(final_inputs)}amix=inputs={len(final_inputs)}:"
            "normalize=0:dropout_transition=2[aout]"
        )

    return filters, "[aout]"


def resolve_export_profile(profile_name: str) -> dict[str, str]:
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


def resolve_resolution(value: str) -> tuple[int, int]:
    known = {
        "720p": (1280, 720),
        "1080p": (1920, 1080),
        "1440p": (2560, 1440),
        "4k": (3840, 2160),
        "1080x1920": (1080, 1920),
        "1920x1080": (1920, 1080),
        "3840x2160": (3840, 2160),
    }
    lower = value.lower()
    if lower in known:
        return known[lower]
    if "x" in lower:
        width, height = lower.split("x", 1)
        if width.isdigit() and height.isdigit():
            return int(width), int(height)
    return 1920, 1080


def map_contrast(value: object) -> float:
    if isinstance(value, int | float):
        return float(value)
    mapping = {"low": 0.9, "medium": 1.0, "high": 1.15}
    return mapping.get(str(value).lower(), 1.0)


def map_saturation(value: object) -> float:
    if isinstance(value, int | float):
        return float(value)
    mapping = {"low": 0.9, "medium": 1.0, "high": 1.2}
    return mapping.get(str(value).lower(), 1.0)


def map_temperature(value: object) -> tuple[float, float]:
    value_str = str(value).lower()
    if value_str in {"warm", "hot"}:
        return 0.04, -0.03
    if value_str in {"cool", "cold"}:
        return -0.03, 0.04
    return 0.0, 0.0


def build_color_grade_filter(
    *, contrast: float, saturation: float, temp_r: float, temp_b: float
) -> str:
    filters = [f"eq=contrast={contrast}:saturation={saturation}"]
    if temp_r != 0.0 or temp_b != 0.0:
        filters.append(f"colorbalance=rs={temp_r}:bs={temp_b}")
    return ",".join(filters)
