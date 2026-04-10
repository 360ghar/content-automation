from __future__ import annotations

from pathlib import Path

from app.services.media_pipeline_planner import (
    build_audio_mix_filters,
    build_video_provider_requests,
    build_xfade_filter_chain,
    format_concat_demuxer_list,
    resolve_export_profile,
    resolve_resolution,
)


def test_build_video_provider_requests_applies_failover_timeout_to_non_terminal_entries() -> None:
    requests = build_video_provider_requests(
        veo3_url="https://veo.example",
        veo3_api_key="veo-key",
        primary_url="https://video.example",
        primary_api_key="video-key",
        fallback_url="https://fallback.example",
        fallback_api_key="fallback-key",
        failover_timeout_seconds=20.0,
    )

    assert [(item.provider, item.timeout_seconds) for item in requests] == [
        ("veo3", 20.0),
        ("video_provider", 20.0),
        ("video_provider_fallback", None),
    ]


def test_build_xfade_filter_chain_uses_elapsed_offsets() -> None:
    filters = build_xfade_filter_chain(
        durations=[4.0, 5.0, 6.0],
        transition_style="crossfade",
        transition_duration=0.75,
    )

    assert filters == [
        "[0:v][1:v]xfade=transition=dissolve:duration=0.75:offset=3.25[v1]",
        "[v1][2:v]xfade=transition=dissolve:duration=0.75:offset=7.5[v2]",
        "[v2]format=yuv420p[vout]",
    ]


def test_build_audio_mix_filters_ducks_music_under_dialogue() -> None:
    filters, output_label = build_audio_mix_filters(
        dialogue_count=1,
        music_count=2,
        sfx_count=1,
        duck_threshold=0.12,
        duck_ratio=6.0,
    )

    assert filters == [
        "[1:a]amix=inputs=1:normalize=0[dlg]",
        "[2:a][3:a]amix=inputs=2:normalize=0[mus]",
        "[4:a]amix=inputs=1:normalize=0[sfx]",
        "[mus][dlg]sidechaincompress=threshold=0.12:ratio=6.0:attack=20:release=400[musd]",
        "[dlg][musd][sfx]amix=inputs=3:normalize=0:dropout_transition=2[aout]",
    ]
    assert output_label == "[aout]"


def test_format_concat_demuxer_list_escapes_single_quotes() -> None:
    manifest = format_concat_demuxer_list([Path("/tmp/hero's-shot.mp4")])

    assert manifest == "file '/tmp/hero'\\''s-shot.mp4'"


def test_resolve_export_profile_and_resolution_keep_existing_defaults() -> None:
    profile = resolve_export_profile("archive_prores")

    assert profile["format"] == "mov"
    assert profile["video_codec"] == "prores_ks"
    assert resolve_resolution("1080x1920") == (1080, 1920)
    assert resolve_resolution("bad-value") == (1920, 1080)
