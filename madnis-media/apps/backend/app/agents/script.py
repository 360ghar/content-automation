import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, ValidationError
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.agents.schemas import CreativeBrief
from app.core.config import settings
from app.models import (
    MasterScript,
    ShotDefinition,
)
from app.utils.logger import summarize_validation_errors

logger = logging.getLogger(__name__)
StreamHandler = Callable[[str], Awaitable[None]]
PreviewFormatter = Callable[[Any], str | None]


def _get_shot_type_aliases() -> dict[str, str]:
    from app.pipeline import script_normalization

    return script_normalization.SHOT_TYPE_ALIASES


# Re-export SHOT_TYPE_ALIASES for backward compatibility at attribute level.
# Callers that do ``from app.agents.script import SHOT_TYPE_ALIASES`` will
# receive this dict; the lazy import avoids triggering ``app.pipeline.__init__``
# at module-load time.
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
VALIDATION_INPUT_LOG_LIMIT = 4000


class StructuredOutputValidationError(Exception):
    def __init__(
        self,
        *,
        stage: str,
        validation_errors: list[dict[str, Any]],
        raw_payload: Any,
        normalized_payload: Any | None = None,
    ) -> None:
        self.stage = stage
        self.validation_errors = validation_errors
        self.raw_payload = raw_payload
        self.normalized_payload = normalized_payload
        super().__init__(f"Structured output validation failed for {stage}")


def _truncate_validation_input(value: Any) -> str:
    return repr(value)[:VALIDATION_INPUT_LOG_LIMIT]


def _normalize_shot_type(value: Any) -> str | None:
    """Domain-specific: normalise a shot type string via SHOT_TYPE_ALIASES.

    Delegates to :func:`app.pipeline.script_normalization.normalize_shot_type`.
    """
    from app.pipeline.script_normalization import normalize_shot_type

    return normalize_shot_type(value)


def _normalize_master_script_payload(payload: Any) -> dict[str, Any]:
    """Normalise a raw master-script dict into canonical form.

    Delegates to :func:`app.pipeline.script_normalization.normalize_master_script_payload`.
    """
    from app.pipeline.script_normalization import normalize_master_script_payload

    return normalize_master_script_payload(payload)


class ScriptGenerationState(BaseModel):
    project_id: UUID
    current_pass: int = 1
    structure_generated: bool = False
    shots_expanded: bool = False
    validated: bool = False
    errors: list[str] = Field(default_factory=list)


SCRIPT_SYSTEM_PROMPT = """You are a professional screenwriter and script supervisor.
You have expertise in visual storytelling.
Your role is to transform creative briefs into detailed, production-ready master scripts.

You understand:
- Three-act structure and pacing
- Visual storytelling techniques
- Camera angles and their emotional impact
- Character continuity and development
- Production constraints and requirements

Generate structured, actionable content that can be directly used for video production.
Be precise with timing, character references, and visual descriptions."""


class ScriptAgent:
    def __init__(
        self,
        model_name: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
    ):
        provider_kwargs: dict[str, Any] = {}
        if api_key:
            provider_kwargs["api_key"] = api_key
        elif settings.OPENAI_API_KEY:
            provider_kwargs["api_key"] = settings.OPENAI_API_KEY
        resolved_base_url = base_url or settings.OPENAI_BASE_URL
        if resolved_base_url:
            provider_kwargs["base_url"] = resolved_base_url

        provider = OpenAIProvider(**provider_kwargs)
        model = OpenAIChatModel(model_name or settings.OPENAI_MODEL or "gpt-4o", provider=provider)

        self.structure_agent = Agent(
            model,
            system_prompt=SCRIPT_SYSTEM_PROMPT,
            output_type=dict[str, Any],
            retries=3,
        )
        self.shot_agent = Agent(
            model,
            system_prompt=SCRIPT_SYSTEM_PROMPT,
            output_type=list[ShotDefinition],
            retries=3,
        )

    async def _run_streamed_output(
        self,
        agent: Agent,
        prompt: str,
        *,
        stream_handler: StreamHandler | None = None,
        text_stream: bool = False,
        preview_formatter: PreviewFormatter | None = None,
    ) -> Any:
        timeout = settings.AI_AGENT_SCRIPT_TIMEOUT
        if stream_handler is None:
            result = await asyncio.wait_for(
                agent.run(prompt),
                timeout=timeout,
            )
            return result.output

        async def _execute() -> Any:
            async with agent.run_stream(prompt) as result:
                if text_stream:
                    async for chunk in result.stream_text(delta=True):
                        if chunk:
                            await stream_handler(chunk)
                else:
                    format_preview = preview_formatter or self._string_preview
                    last_preview: str | None = None
                    async for output in result.stream_output():
                        preview = format_preview(output)
                        if preview and preview != last_preview:
                            await stream_handler(preview)
                            last_preview = preview
                return await result.get_output()

        return await asyncio.wait_for(
            _execute(),
            timeout=timeout,
        )

    @staticmethod
    def _value(data: Any, key: str, default: Any = None) -> Any:
        if isinstance(data, dict):
            return data.get(key, default)
        return getattr(data, key, default)

    @classmethod
    def _string_preview(cls, value: Any) -> str | None:
        text = str(value or "").strip()
        return text or None

    @classmethod
    def _format_master_script_preview(cls, value: Any) -> str | None:
        metadata = cls._value(value, "metadata")
        title = str(cls._value(metadata, "title") or "").strip()
        shots = cls._value(value, "shots")
        characters = cls._value(value, "characters")
        locations = cls._value(value, "locations")

        lines = [title] if title else []
        if isinstance(shots, list):
            lines.append(f"Shots: {len(shots)}")
        if isinstance(characters, dict):
            lines.append(f"Characters: {len(characters)}")
        if isinstance(locations, dict):
            lines.append(f"Locations: {len(locations)}")

        return "\n".join(lines) if lines else None

    @classmethod
    def _format_shot_sequence_preview(cls, value: Any) -> str | None:
        if not isinstance(value, list):
            return "Refining shot details..."

        lines = [f"Detailed shots: {len(value)}"]
        for shot in value[:3]:
            shot_id = str(cls._value(shot, "shot_id") or "").strip()
            action = str(cls._value(shot, "action_description") or "").strip()
            shot_label = action or shot_id
            if shot_label:
                lines.append(shot_label)

        return "\n".join(lines) if lines else None

    @staticmethod
    def _validation_errors(exc: ValidationError) -> list[dict[str, Any]]:
        details: list[dict[str, Any]] = []
        for error in exc.errors():
            details.append(
                {
                    "field": ".".join(str(p) for p in error.get("loc", [])),
                    "type": error.get("type"),
                    "message": error.get("msg"),
                    "received": _truncate_validation_input(error.get("input")),
                }
            )
        return details

    @staticmethod
    def _structured_validation_error(
        *,
        stage: str,
        field: str,
        message: str,
        raw_payload: Any,
    ) -> StructuredOutputValidationError:
        return StructuredOutputValidationError(
            stage=stage,
            validation_errors=[{"field": field, "message": message, "type": "value_error"}],
            raw_payload=raw_payload,
            normalized_payload=raw_payload,
        )

    @staticmethod
    def _duration_total(master_script: MasterScript) -> float:
        return float(sum(shot.duration_seconds for shot in master_script.shots))

    def _rebalance_script_durations(
        self,
        master_script: MasterScript,
        *,
        target_duration: float | None = None,
    ) -> MasterScript:
        if not master_script.shots:
            return master_script

        target_total = float(
            target_duration
            or master_script.metadata.target_duration
            or self._duration_total(master_script)
            or len(master_script.shots)
        )
        target_total = max(target_total, 1.0)

        current_total = self._duration_total(master_script)
        if current_total <= 0:
            even_duration = round(target_total / len(master_script.shots), 2)
            for shot in master_script.shots:
                shot.duration_seconds = max(even_duration, 0.5)
        else:
            scale = target_total / current_total
            for shot in master_script.shots:
                shot.duration_seconds = max(round(shot.duration_seconds * scale, 2), 0.5)

        delta = round(target_total - self._duration_total(master_script), 2)
        if master_script.shots:
            master_script.shots[-1].duration_seconds = max(
                round(master_script.shots[-1].duration_seconds + delta, 2),
                0.5,
            )

        for index, shot in enumerate(master_script.shots):
            shot.order_index = index
        master_script.metadata.target_duration = target_total
        return master_script

    def _enforce_brief_invariants(
        self,
        master_script: MasterScript,
        brief: CreativeBrief,
    ) -> MasterScript:
        if not master_script.metadata.title:
            raise self._structured_validation_error(
                stage="master_script",
                field="metadata.title",
                message="Title is required",
                raw_payload=master_script.model_dump(mode="json"),
            )
        if not master_script.shots:
            raise self._structured_validation_error(
                stage="master_script",
                field="shots",
                message="At least one shot is required",
                raw_payload=master_script.model_dump(mode="json"),
            )

        brief_character_ids = {
            character.character_id for character in brief.main_characters if character.character_id
        }
        missing_characters = sorted(brief_character_ids - set(master_script.characters.keys()))
        if missing_characters:
            raise StructuredOutputValidationError(
                stage="master_script",
                validation_errors=[
                    {
                        "field": "characters",
                        "message": f"Missing brief characters: {', '.join(missing_characters)}",
                        "type": "value_error",
                    }
                ],
                raw_payload=master_script.model_dump(mode="json"),
                normalized_payload=master_script.model_dump(mode="json"),
            )

        return self._rebalance_script_durations(
            master_script,
            target_duration=brief.target_duration or master_script.metadata.target_duration,
        )

    def _validate_master_script_payload(
        self,
        payload: Any,
        *,
        stage: str,
    ) -> MasterScript:
        if isinstance(payload, MasterScript):
            return payload

        if isinstance(payload, BaseModel):
            payload = payload.model_dump(mode="json")

        if not isinstance(payload, dict):
            raise StructuredOutputValidationError(
                stage=stage,
                validation_errors=[
                    {
                        "field": "root",
                        "message": "Output must be a JSON object",
                        "type": "type_error.dict",
                        "received": _truncate_validation_input(payload),
                    }
                ],
                raw_payload=payload,
            )

        normalized_payload = _normalize_master_script_payload(payload)
        try:
            return MasterScript.model_validate(normalized_payload)
        except ValidationError as exc:
            validation_errors = self._validation_errors(exc)
            logger.error(
                "script.validation_failed",
                extra={"stage": stage, **summarize_validation_errors(validation_errors)},
            )
            raise StructuredOutputValidationError(
                stage=stage,
                validation_errors=validation_errors,
                raw_payload=payload,
                normalized_payload=normalized_payload,
            ) from exc

    def _build_structure_prompt(self, brief: CreativeBrief) -> str:
        character_info = [
            {
                "character_id": c.character_id,
                "name": c.name,
                "role": c.role,
                "description": c.description,
            }
            for c in brief.main_characters
        ]
        return f"""Generate a master script structure from this creative brief.

Creative Brief:
- Title: {brief.title}
- Logline: {brief.logline}
- Main Characters: {character_info}
- Setting: {brief.setting}
- Three-Act Structure: {brief.three_act_structure}
- Visual Tone: {brief.visual_tone}
- Target Duration: {brief.target_duration} seconds
- Technical Specs: {brief.technical_specs}

Create a MasterScript JSON object with:
1. metadata: Project metadata including title, logline, target duration, etc.
2. style_guide: Visual style guide based on the brief
3. characters: CharacterDefinition objects for each main character
4. locations: LocationDefinition objects for key locations mentioned
5. props: PropDefinition objects for significant props
6. shots: High-level shot definitions (one per major beat)

CRITICAL ID REQUIREMENTS:
- Use the EXACT character_id values from the Main Characters list above for each CharacterDefinition
- The characters dictionary key MUST match the character_id field
- Shots MUST reference these exact character_id values in characters_present
- Generate location_id and prop_id as lowercase snake_case from names (e.g., "Dark Forest" -> "dark_forest"). Do NOT use spaces, hyphens, or mixed case in IDs. All IDs must contain only lowercase letters, digits, and underscores.
- All shots must have shot_id, shot_type, duration_seconds (> 0), and order_index (>= 0)

CRITICAL JSON SHAPE REQUIREMENTS:
- Every list-valued field MUST be emitted as a JSON array, even when there is only one item
- Never emit a bare string for list fields like hair.accessories, distinguishing_features, items, personality_traits, associated_characters, characters_present, props_present, continuity_notes, dialogue, or sfx_cues
- Use null for missing optional scalar fields, never "n/a", "none", or empty strings
- metadata.title is required and must equal the creative brief title
- At least one shot is required

CHARACTER DEFINITION REQUIREMENTS (for visual consistency):
For each CharacterDefinition, populate ALL fields with specific details:
- demographics: age (e.g., "25", "elderly"), gender, ethnicity, body_type
- facial_features: skin_tone, eye_color, eye_shape, nose_type, jawline, distinguishing_features (list of unique marks)
- hair: color, texture, length, style, accessories (array)
- default_costume: description (overall look) and items (array of clothing pieces)
- voice_profile: pitch, warmth, accent, pace, emotion, speech_patterns (array)
- personality_traits: array of 3-5 key personality descriptors

Return only the JSON object."""

    def _build_master_script_repair_prompt(
        self,
        *,
        repair_context: str,
        raw_payload: Any,
        validation_errors: list[dict[str, Any]],
    ) -> str:
        errors_json = json.dumps(validation_errors, ensure_ascii=False, indent=2)
        payload_json = json.dumps(raw_payload, ensure_ascii=False, indent=2, default=str)
        return f"""Repair this master script JSON so it validates cleanly against the expected schema.

Context:
{repair_context}

Validation errors:
{errors_json}

Current raw payload:
{payload_json}

Requirements:
- Return a complete corrected MasterScript JSON object
- Preserve the existing story intent wherever possible
- Preserve existing character/location/prop IDs and shot ordering exactly unless the validation errors require a local correction
- Every list-valued field MUST be a JSON array, even for one item
- Use null for missing optional scalar values, not "n/a", "none", or empty strings
- Keep character/location/prop dictionary keys aligned with their *_id fields
- Keep shot references aligned with valid character, location, and prop IDs
- The allowed shot_type values are exactly: establishing_wide, medium_shot, close_up, extreme_close_up, over_the_shoulder, pov, reaction, insert, aerial, cutaway
- Preserve or repair metadata.title and positive duration_seconds values for every shot

Return only the corrected JSON object."""

    async def _run_validated_master_script_prompt(
        self,
        prompt: str,
        *,
        stage: str,
        repair_context: str,
        stream_handler: StreamHandler | None = None,
    ) -> MasterScript:
        raw_output = await self._run_streamed_output(
            self.structure_agent,
            prompt,
            stream_handler=stream_handler,
            preview_formatter=self._format_master_script_preview,
        )
        validation_exc: StructuredOutputValidationError | None = None
        try:
            return self._validate_master_script_payload(raw_output, stage=stage)
        except StructuredOutputValidationError as exc:
            validation_exc = exc
            logger.warning(
                "Master script payload failed validation, attempting structured repair",
                extra={
                    "stage": stage,
                    "error_count": len(exc.validation_errors),
                },
            )

        repair_prompt = self._build_master_script_repair_prompt(
            repair_context=repair_context,
            raw_payload=validation_exc.raw_payload if validation_exc else raw_output,
            validation_errors=validation_exc.validation_errors if validation_exc else [],
        )
        repaired_output = await self._run_streamed_output(
            self.structure_agent,
            repair_prompt,
            stream_handler=stream_handler,
            preview_formatter=self._format_master_script_preview,
        )
        return self._validate_master_script_payload(repaired_output, stage=stage)

    async def generate_structure(
        self,
        brief: CreativeBrief,
        stream_handler: StreamHandler | None = None,
    ) -> MasterScript:
        logger.info(
            "Starting script structure generation",
            extra={"title": brief.title, "target_duration": brief.target_duration},
        )
        prompt = self._build_structure_prompt(brief)

        try:
            logger.debug(
                "Calling AI for script structure generation", extra={"prompt_len": len(prompt)}
            )
            master_script = await self._run_validated_master_script_prompt(
                prompt,
                stage="master_script",
                repair_context=f"Creative brief title: {brief.title}",
                stream_handler=stream_handler,
            )
            master_script = self._enforce_brief_invariants(master_script, brief)
            logger.info(
                "Script structure generated successfully",
                extra={
                    "shots": len(master_script.shots),
                    "characters": len(master_script.characters),
                    "locations": len(master_script.locations),
                },
            )
            return master_script
        except asyncio.TimeoutError:
            logger.error(
                "Script structure generation timed out",
                extra={"timeout": settings.AI_AGENT_SCRIPT_TIMEOUT},
            )
            raise
        except StructuredOutputValidationError:
            raise
        except Exception as e:
            logger.exception(
                "Script structure generation failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def expand_shots(
        self,
        master_script: MasterScript,
        stream_handler: StreamHandler | None = None,
    ) -> MasterScript:
        logger.info(
            "Starting shot expansion",
            extra={
                "title": master_script.metadata.title,
                "shot_count": len(master_script.shots),
            },
        )

        sem = asyncio.Semaphore(settings.PIPELINE_SHOT_EXPANSION_CONCURRENCY)

        async def expand_one(i: int, shot: ShotDefinition) -> list[ShotDefinition]:
            async with sem:
                logger.debug(
                    f"Expanding shot {i + 1}/{len(master_script.shots)}",
                    extra={"shot_id": shot.shot_id, "shot_type": shot.shot_type},
                )
                prompt = f"""Expand this high-level shot into detailed shot sequence.

Master Script Context:
- Title: {master_script.metadata.title}
- Characters: {list(master_script.characters.keys())}
- Locations: {list(master_script.locations.keys())}
- Props: {list(master_script.props.keys())}

Current Shot:
- Shot ID: {shot.shot_id}
- Shot Type: {shot.shot_type}
- Duration: {shot.duration_seconds}s
- Characters Present: {shot.characters_present}
- Location: {shot.location_id}
- Action: {shot.action_description}

Generate 1-3 detailed shots that:
1. Break down the action into specific visual moments
2. Use only these shot types: establishing_wide, medium_shot, close_up, extreme_close_up, over_the_shoulder, pov, reaction, insert, aerial, cutaway
3. Include camera movement where appropriate
4. Add dialogue and emotional beats
5. Maintain character and location consistency using ONLY the allowed IDs listed above
6. dialogue.character_id must use ONLY IDs from Characters above
7. location_id must use ONLY IDs from Locations above
8. props_present must use ONLY IDs from Props above
9. The returned child shot durations should sum to approximately {shot.duration_seconds}s (within +/-10% is acceptable)
10. Each shot should have unique shot_id

Return a list of ShotDefinition objects."""

                try:
                    expanded_output = await self._run_streamed_output(
                        self.shot_agent,
                        prompt,
                        stream_handler=stream_handler,
                        preview_formatter=self._format_shot_sequence_preview,
                    )
                    expanded_count = len(expanded_output)
                    logger.debug(
                        f"Shot {i + 1}/{len(master_script.shots)} expanded into {expanded_count} shots",
                        extra={"shot_id": shot.shot_id, "expanded_count": expanded_count},
                    )
                    return expanded_output
                except asyncio.TimeoutError:
                    logger.error(
                        "Shot expansion timed out",
                        extra={
                            "shot_id": shot.shot_id,
                            "timeout": settings.AI_AGENT_SCRIPT_TIMEOUT,
                        },
                    )
                    raise
                except ValidationError as e:
                    logger.error(
                        "script.validation_failed",
                        extra={
                            "stage": "shot_expansion",
                            "shot_id": shot.shot_id,
                            **summarize_validation_errors(
                                [
                                    {
                                        "field": ".".join(str(p) for p in error.get("loc", [])),
                                        "received": _truncate_validation_input(error.get("input")),
                                        "expected": error.get("type"),
                                    }
                                    for error in e.errors()
                                ]
                            ),
                        },
                    )
                    raise
                except Exception as e:
                    logger.exception(
                        "Shot expansion failed",
                        extra={"shot_id": shot.shot_id, "error_type": type(e).__name__},
                    )
                    raise

        results = await asyncio.gather(
            *[expand_one(i, shot) for i, shot in enumerate(master_script.shots)],
            return_exceptions=True,
        )

        expanded_shots: list[ShotDefinition] = []
        try:
            for parent_shot, shot_list in zip(master_script.shots, results, strict=False):
                if isinstance(shot_list, BaseException):
                    logger.warning(
                        "Shot expansion failed, marking for manual review",
                        extra={
                            "shot_id": parent_shot.shot_id,
                            "error": str(shot_list),
                            "error_type": type(shot_list).__name__,
                        },
                    )
                    # Flag the parent shot for manual review instead of silently
                    # falling back to the unexpanded version.
                    flagged_shot = parent_shot.model_copy(update={
                        "expansion_failed": True,
                        "continuity_notes": [
                            *parent_shot.continuity_notes,
                            (
                                f"[MANUAL_REVIEW_REQUIRED] Shot expansion failed: "
                                f"{type(shot_list).__name__}: {shot_list}"
                            ),
                        ],
                    })
                    expanded_shots.append(flagged_shot)
                    continue
                temp_script = MasterScript.model_validate(master_script.model_dump(mode="json"))
                temp_script.shots = list(shot_list)
                temp_script = self._rebalance_script_durations(
                    temp_script,
                    target_duration=parent_shot.duration_seconds,
                )
                validated_parent_script = MasterScript.model_validate(
                    temp_script.model_dump(mode="json")
                )
                expanded_shots.extend(validated_parent_script.shots)

            temp_script = MasterScript.model_validate(master_script.model_dump(mode="json"))
            temp_script.shots = expanded_shots
            temp_script = self._rebalance_script_durations(
                temp_script,
                target_duration=master_script.metadata.target_duration,
            )
            validated_script = MasterScript.model_validate(temp_script.model_dump(mode="json"))
            for index, shot in enumerate(validated_script.shots):
                shot.order_index = index
            master_script = validated_script
        except ValidationError as exc:
            raise StructuredOutputValidationError(
                stage="shot_expansion",
                validation_errors=self._validation_errors(exc),
                raw_payload=expanded_shots,
                normalized_payload=expanded_shots,
            ) from exc
        logger.info(
            "Shot expansion completed",
            extra={
                "total_shots": len(master_script.shots),
                "total_duration": self._duration_total(master_script),
            },
        )
        return master_script

    async def validate_script(self, master_script: MasterScript) -> tuple[bool, list[str]]:
        logger.debug(
            "Starting script validation",
            extra={
                "shots": len(master_script.shots),
                "characters": len(master_script.characters),
            },
        )
        errors: list[str] = []

        character_ids = set(master_script.characters.keys())
        location_ids = set(master_script.locations.keys())
        prop_ids = set(master_script.props.keys())

        for i, shot in enumerate(master_script.shots):
            for char_id in shot.characters_present:
                if char_id not in character_ids:
                    errors.append(f"Shot {i} ({shot.shot_id}): Unknown character_id '{char_id}'")

            if shot.location_id and shot.location_id not in location_ids:
                errors.append(
                    f"Shot {i} ({shot.shot_id}): Unknown location_id '{shot.location_id}'"
                )

            for prop_id in shot.props_present:
                if prop_id not in prop_ids:
                    errors.append(f"Shot {i} ({shot.shot_id}): Unknown prop_id '{prop_id}'")

        for i in range(1, len(master_script.shots)):
            prev_action = master_script.shots[i - 1].action_description
            curr_action = master_script.shots[i].action_description
            if (
                prev_action
                and curr_action
                and prev_action.lower().strip() == curr_action.lower().strip()
            ):
                errors.append(f"Shots {i - 1} and {i} have duplicate action descriptions")

        target_duration = master_script.metadata.target_duration or 60.0
        total_duration = sum(shot.duration_seconds for shot in master_script.shots)
        min_duration = target_duration * 0.8
        max_duration = target_duration * 1.2

        if total_duration < min_duration:
            errors.append(
                f"Total duration {total_duration}s is below 80% of target {target_duration}s"
            )
        elif total_duration > max_duration:
            errors.append(
                f"Total duration {total_duration}s exceeds 120% of target {target_duration}s"
            )

        is_valid = len(errors) == 0
        logger.info(
            "Script validation completed",
            extra={
                "is_valid": is_valid,
                "error_count": len(errors),
                "total_duration": total_duration,
                "target_duration": target_duration,
            },
        )
        if not is_valid:
            logger.warning(
                "Script validation errors found",
                extra={"errors": errors[:5]},  # Log first 5 errors
            )
        return is_valid, errors

    async def fix_validation_errors(
        self, master_script: MasterScript, errors: list[str]
    ) -> MasterScript:
        logger.info(
            "Starting script fix for validation errors",
            extra={"error_count": len(errors), "errors": errors[:3]},
        )
        if errors and all("duration" in error.lower() for error in errors):
            return self._rebalance_script_durations(master_script)

        prompt = f"""Fix the following validation errors in this master script.

Current Master Script:
{json.dumps(master_script.model_dump(mode="json"), ensure_ascii=False, indent=2, default=str)}

Validation Errors:
{chr(10).join(f"- {e}" for e in errors)}

Generate a corrected MasterScript that:
1. Preserves metadata.title, dictionary IDs, shot order, and shot IDs unless a validation error requires a local fix
2. Removes or fixes references to unknown IDs using only existing character/location/prop IDs
3. Ensures no duplicate consecutive action descriptions
4. Adjusts shot durations to meet the exact target duration requirements
5. Maintains narrative coherence
6. Emits arrays for every list-valued field, even when only one item exists
7. Uses only these shot_type values: establishing_wide, medium_shot, close_up, extreme_close_up, over_the_shoulder, pov, reaction, insert, aerial, cutaway

Return only the corrected MasterScript JSON object."""

        try:
            fixed_script = await self._run_validated_master_script_prompt(
                prompt,
                stage="master_script_fix",
                repair_context=f"Fixing validation errors for {master_script.metadata.title}",
            )
            logger.info(
                "Script fix generated successfully",
                extra={"shots": len(fixed_script.shots)},
            )
            return self._rebalance_script_durations(fixed_script)
        except asyncio.TimeoutError:
            logger.error(
                "Script fix generation timed out",
                extra={"timeout": settings.AI_AGENT_SCRIPT_TIMEOUT},
            )
            raise
        except StructuredOutputValidationError:
            raise
        except Exception as e:
            logger.exception(
                "Script fix generation failed",
                extra={"error_type": type(e).__name__},
            )
            raise
