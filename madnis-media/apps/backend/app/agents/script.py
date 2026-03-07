import asyncio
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

logger = logging.getLogger(__name__)
StreamHandler = Callable[[str], Awaitable[None]]
PreviewFormatter = Callable[[Any], str | None]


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
            output_type=MasterScript,
            retries=2,
        )
        self.shot_agent = Agent(
            model,
            system_prompt=SCRIPT_SYSTEM_PROMPT,
            output_type=list[ShotDefinition],
            retries=2,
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
        if stream_handler is None:
            result = await asyncio.wait_for(
                agent.run(prompt),
                timeout=settings.AI_AGENT_CALL_TIMEOUT,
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
            timeout=settings.AI_AGENT_CALL_TIMEOUT,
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

    async def generate_structure(
        self,
        brief: CreativeBrief,
        stream_handler: StreamHandler | None = None,
    ) -> MasterScript:
        logger.info(
            "Starting script structure generation",
            extra={"title": brief.title, "target_duration": brief.target_duration},
        )

        # Build character info with explicit IDs for the AI to use
        character_info = [
            {
                "character_id": c.character_id,
                "name": c.name,
                "role": c.role,
                "description": c.description
            }
            for c in brief.main_characters
        ]

        prompt = f"""Generate a master script structure from this creative brief.

Creative Brief:
- Title: {brief.title}
- Logline: {brief.logline}
- Main Characters: {character_info}
- Setting: {brief.setting}
- Three-Act Structure: {brief.three_act_structure}
- Visual Tone: {brief.visual_tone}
- Target Duration: {brief.target_duration} seconds
- Technical Specs: {brief.technical_specs}

Create a MasterScript with:
1. metadata: Project metadata including title, logline, target duration, etc.
2. style_guide: Visual style guide based on the brief
3. characters: CharacterDefinition objects for each main character - USE THE EXACT character_id VALUES PROVIDED ABOVE
4. locations: LocationDefinition objects for key locations mentioned (generate location_id as snake_case from name)
5. props: PropDefinition objects for significant props (generate prop_id as snake_case from name)
6. shots: High-level shot definitions (one per major beat)

CRITICAL ID REQUIREMENTS:
- Use the EXACT character_id values from the Main Characters list above for each CharacterDefinition
- The characters dictionary key MUST match the character_id field
- Shots MUST reference these exact character_id values in characters_present
- Generate location_id and prop_id as lowercase snake_case from names (e.g., "Dark Forest" -> "dark_forest")
- All shots must have shot_id, shot_type, duration_seconds (> 0), and order_index (>= 0)

CHARACTER DEFINITION REQUIREMENTS (for visual consistency):
For each CharacterDefinition, populate ALL fields with specific details:
- demographics: age (e.g., "25", "elderly"), gender, ethnicity, body_type
- facial_features: skin_tone, eye_color, eye_shape, nose_type, jawline, distinguishing_features (list of unique marks)
- hair: color, texture, length, style, accessories
- default_costume: description (overall look) and items (list of clothing pieces)
- voice_profile: pitch, warmth, accent, pace, emotion
- personality_traits: list of 3-5 key personality descriptors

The more visual detail you provide, the better the character images will match across all shots."""

        try:
            logger.debug("Calling AI for script structure generation", extra={"prompt_len": len(prompt)})
            master_script = await self._run_streamed_output(
                self.structure_agent,
                prompt,
                stream_handler=stream_handler,
                preview_formatter=self._format_master_script_preview,
            )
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
                extra={"timeout": settings.AI_AGENT_CALL_TIMEOUT},
            )
            raise
        except ValidationError as e:
            # Log detailed validation errors
            for error in e.errors():
                logger.error(
                    "Script structure validation error",
                    extra={
                        "field": ".".join(str(p) for p in error.get("loc", [])),
                        "error_type": error.get("type"),
                        "error_msg": error.get("msg"),
                        "received": repr(error.get("input"))[:500],  # Truncate large values
                    },
                )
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
2. Use appropriate shot types (establishing_wide, medium_shot, close_up, etc.)
3. Include camera movement where appropriate
4. Add dialogue and emotional beats
5. Maintain character and location consistency
6. Each shot should have unique shot_id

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
                        extra={"shot_id": shot.shot_id, "timeout": settings.AI_AGENT_CALL_TIMEOUT},
                    )
                    raise
                except ValidationError as e:
                    for error in e.errors():
                        logger.error(
                            "Shot expansion validation error",
                            extra={
                                "shot_id": shot.shot_id,
                                "field": ".".join(str(p) for p in error.get("loc", [])),
                                "error_type": error.get("type"),
                                "error_msg": error.get("msg"),
                                "received": repr(error.get("input"))[:500],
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
            *[expand_one(i, shot) for i, shot in enumerate(master_script.shots)]
        )

        expanded_shots: list[ShotDefinition] = []
        for shot_list in results:
            expanded_shots.extend(shot_list)

        master_script.shots = expanded_shots
        logger.info(
            "Shot expansion completed",
            extra={"total_shots": len(expanded_shots)},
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
        prompt = f"""Fix the following validation errors in this master script.

Current Master Script:
- Title: {master_script.metadata.title}
- Characters: {list(master_script.characters.keys())}
- Locations: {list(master_script.locations.keys())}
- Props: {list(master_script.props.keys())}
- Total Shots: {len(master_script.shots)}

Validation Errors:
{chr(10).join(f"- {e}" for e in errors)}

Generate a corrected MasterScript that:
1. Removes or fixes references to unknown IDs
2. Ensures no duplicate consecutive action descriptions
3. Adjusts shot durations to meet target duration requirements
4. Maintains narrative coherence

Return the complete corrected MasterScript."""

        try:
            result = await asyncio.wait_for(
                self.structure_agent.run(prompt),
                timeout=settings.AI_AGENT_CALL_TIMEOUT,
            )
            fixed_script = result.output
            logger.info(
                "Script fix generated successfully",
                extra={"shots": len(fixed_script.shots)},
            )
            return fixed_script
        except asyncio.TimeoutError:
            logger.error(
                "Script fix generation timed out",
                extra={"timeout": settings.AI_AGENT_CALL_TIMEOUT},
            )
            raise
        except ValidationError as e:
            # Log detailed validation errors
            for error in e.errors():
                logger.error(
                    "Script fix validation error",
                    extra={
                        "field": ".".join(str(p) for p in error.get("loc", [])),
                        "error_type": error.get("type"),
                        "error_msg": error.get("msg"),
                        "received": repr(error.get("input"))[:500],
                    },
                )
            raise
        except Exception as e:
            logger.exception(
                "Script fix generation failed",
                extra={"error_type": type(e).__name__},
            )
            raise
