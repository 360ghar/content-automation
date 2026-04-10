"""Pure data-transformation helpers for normalising master-script payloads.

Extracted from ``app.agents.script`` so that the heavy normalisation logic
lives in a dedicated module with no agent / orchestrator state dependencies.
"""

from __future__ import annotations

import logging
from copy import deepcopy
from typing import Any

from app.utils.coerce import (
    coerce_float,
    coerce_int,
    ensure_dict,
    ensure_list,
    ensure_positive_duration,
    normalize_optional_string,
    normalize_string_list,
    register_alias,
    resolve_reference,
    resolve_reference_list,
    slugify_identifier,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Shot-type alias map
# ---------------------------------------------------------------------------

SHOT_TYPE_ALIASES: dict[str, str] = {
    "establishing": "establishing_wide",
    "establishing_shot": "establishing_wide",
    "wide": "establishing_wide",
    "wide_shot": "establishing_wide",
    "medium": "medium_shot",
    "medium_wide": "medium_shot",
    "medium_wide_handheld": "medium_shot",
    "medium wide": "medium_shot",
    "medium wide handheld": "medium_shot",
    "close": "close_up",
    "closeup": "close_up",
    "extreme_closeup": "extreme_close_up",
    "extreme close up": "extreme_close_up",
    "extreme closeup": "extreme_close_up",
    "ots": "over_the_shoulder",
    "over shoulder": "over_the_shoulder",
    "over_the_shoulder_shot": "over_the_shoulder",
    "point_of_view": "pov",
    "point of view": "pov",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def normalize_shot_type(value: Any) -> str | None:
    """Domain-specific: normalise a shot type string via SHOT_TYPE_ALIASES."""
    normalized = normalize_optional_string(value)
    if normalized is None:
        return None
    key = slugify_identifier(normalized, normalized)
    return SHOT_TYPE_ALIASES.get(key, key)


# ---------------------------------------------------------------------------
# Main normalisation entry-point
# ---------------------------------------------------------------------------


def normalize_master_script_payload(payload: Any) -> dict[str, Any]:
    """Normalise a raw master-script dict into a canonical form.

    This is a pure data transformation with no side-effects beyond logging.
    """
    if not isinstance(payload, dict):
        return {}

    normalized = deepcopy(payload)
    metadata = ensure_dict(normalized.get("metadata"))
    metadata["title"] = normalize_optional_string(
        metadata.get("title")
    ) or normalize_optional_string(normalized.get("project_title"))
    metadata["logline"] = normalize_optional_string(metadata.get("logline"))
    metadata["genre"] = normalize_optional_string(metadata.get("genre"))
    metadata["sub_genre"] = normalize_optional_string(metadata.get("sub_genre"))
    metadata["overall_tone"] = normalize_optional_string(metadata.get("overall_tone"))
    metadata["primary_language"] = (
        normalize_optional_string(metadata.get("primary_language")) or "en"
    )
    metadata["subtitle_language"] = normalize_optional_string(metadata.get("subtitle_language"))
    metadata["emotional_arc"] = normalize_optional_string(metadata.get("emotional_arc"))
    metadata["audience_demographic"] = normalize_optional_string(
        metadata.get("audience_demographic")
    )
    metadata["color_palette"] = normalize_string_list(metadata.get("color_palette"))
    target_duration = coerce_float(metadata.get("target_duration")) or coerce_float(
        normalized.get("target_duration")
    )
    if target_duration is not None and target_duration > 0:
        metadata["target_duration"] = target_duration
    normalized["metadata"] = metadata

    style_guide = ensure_dict(normalized.get("style_guide"))
    lighting_philosophy = ensure_dict(style_guide.get("lighting_philosophy"))
    lighting_philosophy["style"] = normalize_optional_string(lighting_philosophy.get("style"))
    lighting_philosophy["time_of_day"] = normalize_optional_string(
        lighting_philosophy.get("time_of_day")
    )
    lighting_philosophy["practical_lighting"] = normalize_string_list(
        lighting_philosophy.get("practical_lighting")
    )
    music_spec = ensure_dict(style_guide.get("music_spec"))
    music_spec["genre"] = normalize_optional_string(music_spec.get("genre"))
    music_spec["key_signature"] = normalize_optional_string(music_spec.get("key_signature"))
    music_spec["emotional_arc"] = normalize_optional_string(music_spec.get("emotional_arc"))
    style_guide["visual_aesthetic"] = normalize_optional_string(style_guide.get("visual_aesthetic"))
    style_guide["lighting_philosophy"] = lighting_philosophy
    style_guide["music_spec"] = music_spec
    normalized["style_guide"] = style_guide

    character_aliases: dict[str, str] = {}
    characters: dict[str, Any] = {}
    for raw_key, raw_value in ensure_dict(normalized.get("characters")).items():
        entry = ensure_dict(raw_value)
        original_id = entry.get("character_id")
        canonical_id = slugify_identifier(raw_key or original_id or entry.get("name"), "character")
        entry["character_id"] = canonical_id
        entry["name"] = (
            normalize_optional_string(entry.get("name")) or canonical_id.replace("_", " ").title()
        )
        entry["role"] = normalize_optional_string(entry.get("role")) or "supporting"

        demographics = ensure_dict(entry.get("demographics"))
        for field in ("age", "gender", "nationality", "ethnicity", "body_type"):
            demographics[field] = normalize_optional_string(demographics.get(field))
        entry["demographics"] = demographics

        facial_features = ensure_dict(entry.get("facial_features"))
        for field in ("skin_tone", "eye_color", "eye_shape", "nose_type", "jawline"):
            facial_features[field] = normalize_optional_string(facial_features.get(field))
        facial_features["distinguishing_features"] = normalize_string_list(
            facial_features.get("distinguishing_features")
        )
        entry["facial_features"] = facial_features

        hair = ensure_dict(entry.get("hair"))
        for field in ("color", "texture", "length", "style"):
            hair[field] = normalize_optional_string(hair.get(field))
        hair["accessories"] = normalize_string_list(hair.get("accessories"))
        entry["hair"] = hair

        default_costume = ensure_dict(entry.get("default_costume"))
        default_costume["description"] = normalize_optional_string(
            default_costume.get("description")
        )
        default_costume["items"] = normalize_string_list(default_costume.get("items"))
        entry["default_costume"] = default_costume

        costume_variations: dict[str, Any] = {}
        for variation_key, variation_value in ensure_dict(entry.get("costume_variations")).items():
            variation = ensure_dict(variation_value)
            variation["description"] = normalize_optional_string(variation.get("description"))
            variation["items"] = normalize_string_list(variation.get("items"))
            costume_variations[str(variation_key)] = variation
        entry["costume_variations"] = costume_variations

        voice_profile = ensure_dict(entry.get("voice_profile"))
        for field in ("pitch", "warmth", "accent", "pace", "emotion"):
            voice_profile[field] = normalize_optional_string(voice_profile.get(field))
        voice_profile["speech_patterns"] = normalize_string_list(
            voice_profile.get("speech_patterns")
        )
        entry["voice_profile"] = voice_profile

        entry["personality_traits"] = normalize_string_list(entry.get("personality_traits"))
        entry["arc_summary"] = normalize_optional_string(entry.get("arc_summary"))
        characters[canonical_id] = entry
        register_alias(character_aliases, canonical_id, raw_key, original_id, entry.get("name"))
    normalized["characters"] = characters

    location_aliases: dict[str, str] = {}
    locations: dict[str, Any] = {}
    for raw_key, raw_value in ensure_dict(normalized.get("locations")).items():
        entry = ensure_dict(raw_value)
        original_id = entry.get("location_id")
        canonical_id = slugify_identifier(raw_key or original_id or entry.get("name"), "location")
        entry["location_id"] = canonical_id
        entry["name"] = (
            normalize_optional_string(entry.get("name")) or canonical_id.replace("_", " ").title()
        )
        entry["category"] = normalize_optional_string(entry.get("category")) or "interior"
        entry["default_time_of_day"] = normalize_optional_string(entry.get("default_time_of_day"))
        entry["default_weather"] = normalize_optional_string(entry.get("default_weather"))
        entry["ambient_mood"] = normalize_optional_string(entry.get("ambient_mood"))
        entry["key_visual_elements"] = normalize_string_list(entry.get("key_visual_elements"))
        entry["sound_ambience"] = normalize_string_list(entry.get("sound_ambience"))
        lighting_notes = ensure_dict(entry.get("lighting_notes"))
        for field in ("primary_source", "color_temperature", "shadow_quality"):
            lighting_notes[field] = normalize_optional_string(lighting_notes.get(field))
        entry["lighting_notes"] = lighting_notes
        locations[canonical_id] = entry
        register_alias(location_aliases, canonical_id, raw_key, original_id, entry.get("name"))
    normalized["locations"] = locations

    props: dict[str, Any] = {}
    prop_aliases: dict[str, str] = {}
    for raw_key, raw_value in ensure_dict(normalized.get("props")).items():
        entry = ensure_dict(raw_value)
        original_id = entry.get("prop_id")
        canonical_id = slugify_identifier(raw_key or original_id or entry.get("name"), "prop")
        entry["prop_id"] = canonical_id
        entry["name"] = (
            normalize_optional_string(entry.get("name")) or canonical_id.replace("_", " ").title()
        )
        entry["description"] = normalize_optional_string(entry.get("description"))
        entry["narrative_significance"] = normalize_optional_string(
            entry.get("narrative_significance")
        )
        entry["associated_characters"] = resolve_reference_list(
            entry.get("associated_characters"),
            character_aliases,
        )
        props[canonical_id] = entry
        register_alias(prop_aliases, canonical_id, raw_key, original_id, entry.get("name"))
    normalized["props"] = props

    shots: list[dict[str, Any]] = []
    shot_count = max(len(ensure_list(normalized.get("shots"))), 1)
    default_shot_duration = (
        max((metadata.get("target_duration") or 0) / shot_count, 1.0)
        if metadata.get("target_duration")
        else 1.0
    )
    for index, raw_shot in enumerate(ensure_list(normalized.get("shots"))):
        shot = ensure_dict(raw_shot)
        raw_shot_id = normalize_optional_string(shot.get("shot_id"))
        shot["shot_id"] = slugify_identifier(raw_shot_id, f"shot_{index + 1:03d}") if raw_shot_id else f"shot_{index + 1:03d}"
        shot["shot_type"] = normalize_shot_type(shot.get("shot_type")) or shot.get("shot_type")
        shot["duration_seconds"] = ensure_positive_duration(
            shot.get("duration_seconds"),
            default_shot_duration,
        )
        shot["camera_movement"] = normalize_optional_string(shot.get("camera_movement"))
        shot["characters_present"] = resolve_reference_list(
            shot.get("characters_present"),
            character_aliases,
        )
        shot["location_id"] = resolve_reference(shot.get("location_id"), location_aliases)
        shot["props_present"] = resolve_reference_list(shot.get("props_present"), prop_aliases)
        shot["action_description"] = normalize_optional_string(shot.get("action_description"))
        dialogue: list[dict[str, Any]] = []
        for raw_line in ensure_list(shot.get("dialogue")):
            line = ensure_dict(raw_line)
            line["character_id"] = (
                resolve_reference(line.get("character_id"), character_aliases)
                or normalize_optional_string(line.get("character_id"))
                or ""
            )
            line["line"] = normalize_optional_string(line.get("line")) or ""
            line["emotion"] = normalize_optional_string(line.get("emotion"))
            line["delivery_note"] = normalize_optional_string(line.get("delivery_note"))
            dialogue.append(line)
        shot["dialogue"] = dialogue
        shot["emotional_beat"] = normalize_optional_string(shot.get("emotional_beat"))
        generation_strategy = ensure_dict(shot.get("generation_strategy"))
        if generation_strategy:
            generation_strategy["type"] = normalize_optional_string(generation_strategy.get("type"))
            shot["generation_strategy"] = generation_strategy
        shot["continuity_notes"] = normalize_string_list(shot.get("continuity_notes"))
        shot["transition_out"] = normalize_optional_string(shot.get("transition_out"))
        sfx_cues: list[dict[str, Any]] = []
        for raw_sfx in ensure_list(shot.get("sfx_cues")):
            cue = ensure_dict(raw_sfx)
            cue["description"] = normalize_optional_string(cue.get("description")) or ""
            if (timing_offset := coerce_float(cue.get("timing_offset"))) is not None:
                cue["timing_offset"] = timing_offset
            if (duration := coerce_float(cue.get("duration"))) is not None:
                cue["duration"] = duration
            sfx_cues.append(cue)
        shot["sfx_cues"] = sfx_cues
        shot["status"] = normalize_optional_string(shot.get("status")) or "pending"
        shot["order_index"] = coerce_int(shot.get("order_index"), default=index)
        shots.append(shot)

    # Deduplicate order_index values: only reassign when actual collisions exist,
    # preserving the relative order of shots as they appear.
    order_indices = [shot.get("order_index", 0) for shot in shots]
    if len(order_indices) != len(set(order_indices)):
        # Sort by existing order_index first to preserve intended ordering,
        # then reassign sequential indices only to colliding entries.
        indexed_shots = list(enumerate(shots))
        indexed_shots.sort(key=lambda pair: pair[1].get("order_index", 0))
        for new_index, (original_index, shot) in enumerate(indexed_shots):
            shot["order_index"] = new_index
        # Restore original list order so downstream logic remains unchanged.
        shots[:] = [pair[1] for pair in sorted(indexed_shots, key=lambda pair: pair[0])]
        logger.warning(
            "Duplicate order_index values detected in shots; reassigning sequential indices while preserving relative order"
        )

    normalized["shots"] = shots

    return normalized
