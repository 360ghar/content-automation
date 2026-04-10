from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.agents.schemas import CharacterSummary, CreativeBrief
from app.agents.script import (
    ScriptAgent,
    StructuredOutputValidationError,
    _normalize_master_script_payload,
)
from app.models import MasterScript
from app.pipeline.phases import Phase1_ScriptGeneration, PhaseExecutionError


def _run(coro):
    return asyncio.run(coro)


def _brief() -> CreativeBrief:
    return CreativeBrief(
        title="Starlight Baby Odyssey",
        logline="A curious baby chases a falling star across a moonlit nursery.",
        main_characters=[
            CharacterSummary(
                character_id="luna_baby",
                name="Luna",
                role="protagonist",
                description="A wide-eyed baby in a star-patterned sleeper.",
            )
        ],
        setting="A moonlit nursery floating above the clouds.",
        three_act_structure="Setup, cosmic chase, gentle bedtime landing.",
        visual_tone="Dreamy cinematic fantasy with soft starlight.",
        target_duration=30,
        technical_specs={"aspect_ratio": "16:9", "frame_rate": 24},
    )


def _valid_master_script_payload() -> dict[str, object]:
    return {
        "metadata": {
            "title": "Starlight Baby Odyssey",
            "logline": "A curious baby chases a falling star across a moonlit nursery.",
            "target_duration": 30,
        },
        "style_guide": {"visual_aesthetic": "Dreamy cinematic fantasy"},
        "characters": {
            "luna_baby": {
                "character_id": "luna_baby",
                "name": "Luna",
                "role": "protagonist",
                "demographics": {"age": "baby"},
                "facial_features": {"distinguishing_features": ["dimple"]},
                "hair": {"color": "brown", "accessories": ["red ribbon"]},
                "default_costume": {
                    "description": "Star-patterned sleeper",
                    "items": ["onesie"],
                },
                "voice_profile": {"speech_patterns": ["soft coos"]},
                "personality_traits": ["curious"],
            }
        },
        "locations": {
            "moonlit_nursery": {
                "location_id": "moonlit_nursery",
                "name": "Moonlit Nursery",
                "category": "interior",
                "key_visual_elements": ["crib", "floating stars"],
                "sound_ambience": ["music box"],
            }
        },
        "props": {
            "falling_star": {
                "prop_id": "falling_star",
                "name": "Falling Star",
                "associated_characters": ["luna_baby"],
            }
        },
        "shots": [
            {
                "shot_id": "shot_001",
                "shot_type": "close_up",
                "duration_seconds": 3,
                "characters_present": ["luna_baby"],
                "location_id": "moonlit_nursery",
                "props_present": ["falling_star"],
                "action_description": "Luna reaches for the glowing star.",
                "continuity_notes": ["Star glow reflects in the crib bars."],
                "order_index": 0,
            }
        ],
    }


def test_normalize_master_script_payload_coerces_string_lists_and_canonicalizes_ids() -> None:
    raw = {
        "metadata": {
            "title": "Starlight Baby Odyssey",
            "logline": "n/a",
            "target_duration": 30,
        },
        "characters": {
            "luna_baby": {
                "character_id": "Luna Baby",
                "name": "Luna",
                "role": "protagonist",
                "facial_features": {"distinguishing_features": "rosy cheeks"},
                "hair": {"color": "brown", "accessories": "red ribbon"},
                "default_costume": {
                    "description": "Star-patterned sleeper",
                    "items": "onesie",
                },
                "voice_profile": {"speech_patterns": "n/a"},
                "personality_traits": "curious",
            }
        },
        "locations": {
            "moonlit_nursery": {
                "name": "Moonlit Nursery",
                "category": "interior",
                "default_weather": "n/a",
                "key_visual_elements": "crib",
                "sound_ambience": "",
            }
        },
        "props": {
            "falling_star": {
                "name": "Falling Star",
                "associated_characters": "none",
            }
        },
        "shots": [
            {
                "shot_id": "shot_001",
                "shot_type": "close_up",
                "duration_seconds": 3,
                "characters_present": "luna_baby",
                "location_id": "moonlit_nursery",
                "props_present": "falling_star",
                "action_description": "Luna reaches for the glowing star.",
                "continuity_notes": "",
                "order_index": 0,
            }
        ],
    }

    normalized = _normalize_master_script_payload(raw)
    script = MasterScript.model_validate(normalized)

    assert script.metadata.logline is None
    assert script.characters["luna_baby"].character_id == "luna_baby"
    assert script.characters["luna_baby"].hair.accessories == ["red ribbon"]
    assert script.characters["luna_baby"].facial_features.distinguishing_features == ["rosy cheeks"]
    assert script.characters["luna_baby"].default_costume.items == ["onesie"]
    assert script.characters["luna_baby"].voice_profile.speech_patterns == []
    assert script.characters["luna_baby"].personality_traits == ["curious"]
    assert script.locations["moonlit_nursery"].location_id == "moonlit_nursery"
    assert script.locations["moonlit_nursery"].default_weather is None
    assert script.locations["moonlit_nursery"].key_visual_elements == ["crib"]
    assert script.locations["moonlit_nursery"].sound_ambience == []
    assert script.props["falling_star"].prop_id == "falling_star"
    assert script.props["falling_star"].associated_characters == []
    assert script.shots[0].characters_present == ["luna_baby"]
    assert script.shots[0].props_present == ["falling_star"]
    assert script.shots[0].continuity_notes == []


def test_generate_structure_repairs_invalid_master_script_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = ScriptAgent.__new__(ScriptAgent)
    agent.structure_agent = object()
    agent.shot_agent = object()

    invalid = _valid_master_script_payload()
    invalid["shots"] = [
        {
            **invalid["shots"][0],
            "shot_type": "bad_type",
        }
    ]
    valid = _valid_master_script_payload()
    outputs = [invalid, valid]
    seen_prompts: list[str] = []

    async def fake_run_streamed_output(self, _agent, prompt: str, **_kwargs):
        seen_prompts.append(prompt)
        return outputs.pop(0)

    monkeypatch.setattr(ScriptAgent, "_run_streamed_output", fake_run_streamed_output)

    result = _run(agent.generate_structure(_brief()))

    assert result.metadata.title == "Starlight Baby Odyssey"
    assert len(seen_prompts) == 2


def test_normalize_master_script_payload_maps_project_title_and_canonicalizes_shot_aliases() -> (
    None
):
    raw = _valid_master_script_payload()
    raw.pop("metadata")
    raw["project_title"] = "Starlight Baby Odyssey"
    raw["shots"] = [
        {
            **raw["shots"][0],
            "shot_type": "medium wide handheld",
            "duration_seconds": "4",
        }
    ]

    normalized = _normalize_master_script_payload(raw)
    script = MasterScript.model_validate(normalized)

    assert script.metadata.title == "Starlight Baby Odyssey"
    assert script.shots[0].shot_type.value == "medium_shot"
    assert script.shots[0].duration_seconds == 4.0


def test_master_script_validation_rejects_unknown_references() -> None:
    payload = _valid_master_script_payload()
    payload["shots"] = [
        {
            **payload["shots"][0],
            "characters_present": ["ghost_character"],
        }
    ]

    with pytest.raises(ValidationError):
        MasterScript.model_validate(payload)


def test_generate_structure_requires_brief_characters_to_survive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = ScriptAgent.__new__(ScriptAgent)
    agent.structure_agent = object()
    agent.shot_agent = object()

    payload = MasterScript.model_validate(_valid_master_script_payload())
    payload.characters = {}

    async def fake_run_validated_master_script_prompt(self, *args, **kwargs):
        return payload

    monkeypatch.setattr(
        ScriptAgent,
        "_run_validated_master_script_prompt",
        fake_run_validated_master_script_prompt,
    )

    with pytest.raises(StructuredOutputValidationError) as exc_info:
        _run(agent.generate_structure(_brief()))

    assert exc_info.value.stage == "master_script"
    assert exc_info.value.validation_errors[0]["field"] == "characters"


def test_fix_validation_errors_duration_only_uses_numeric_rebalance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = ScriptAgent.__new__(ScriptAgent)
    agent.structure_agent = object()
    agent.shot_agent = object()

    script = MasterScript.model_validate(_valid_master_script_payload())
    script.metadata.target_duration = 60

    async def fail_if_called(*_args, **_kwargs):
        raise AssertionError("LLM repair path should not be used for duration-only errors")

    monkeypatch.setattr(
        ScriptAgent,
        "_run_validated_master_script_prompt",
        fail_if_called,
    )

    fixed = _run(
        agent.fix_validation_errors(
            script,
            ["Total duration 3.0s is below 80% of target 60.0s"],
        )
    )

    total_duration = sum(shot.duration_seconds for shot in fixed.shots)

    assert total_duration == pytest.approx(60.0)


def test_phase1_script_generation_returns_checkpoint_for_unrepairable_structure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    phase = Phase1_ScriptGeneration()
    project_id = uuid4()

    async def _noop_async(*_args, **_kwargs) -> None:
        return None

    async def fake_generate_structure(*_args, **_kwargs):
        raise StructuredOutputValidationError(
            stage="master_script",
            validation_errors=[
                {
                    "field": "characters.luna_baby.hair.accessories",
                    "message": "Input should be a valid list",
                }
            ],
            raw_payload={"characters": {"luna_baby": {"hair": {"accessories": "red ribbon"}}}},
        )

    monkeypatch.setattr("app.pipeline.phases.emit_artifact_upsert", _noop_async)
    monkeypatch.setattr("app.pipeline.phases.emit_artifact_complete", _noop_async)
    monkeypatch.setattr("app.pipeline.phases.emit_phase_item_progress", _noop_async)
    phase.agent = SimpleNamespace(generate_structure=fake_generate_structure)

    result = _run(
        phase.execute(
            project_id,
            {
                "creative_brief": _brief().model_dump(mode="json"),
            },
        )
    )

    assert result.success is False
    assert result.checkpoint_required is True
    assert result.data is not None
    assert result.data["failed_stage"] == "master_script"
    assert "validation" in str(result.error).lower()


def test_phase1_script_generation_bubbles_timeout_for_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    phase = Phase1_ScriptGeneration()
    project_id = uuid4()

    async def _noop_async(*_args, **_kwargs) -> None:
        return None

    async def fake_generate_structure(*_args, **_kwargs):
        raise asyncio.TimeoutError

    monkeypatch.setattr("app.pipeline.phases.emit_artifact_upsert", _noop_async)
    monkeypatch.setattr("app.pipeline.phases.emit_artifact_complete", _noop_async)
    monkeypatch.setattr("app.pipeline.phases.emit_phase_item_progress", _noop_async)
    phase.agent = SimpleNamespace(generate_structure=fake_generate_structure)

    with pytest.raises(PhaseExecutionError) as exc_info:
        _run(
            phase.execute(
                project_id,
                {
                    "creative_brief": _brief().model_dump(mode="json"),
                },
            )
        )
    assert exc_info.value.error_code == "TIMEOUT"
