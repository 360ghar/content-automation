import asyncio
import json
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.core.config import settings
from app.models import ShotDefinition
from app.services.ai_provider_service import get_ai_service
from app.utils.logger import summarize_validation_errors

logger = logging.getLogger(__name__)

StreamHandler = Callable[[str], Awaitable[None]]
PreviewFormatter = Callable[[Any], str | None]


class QCResult(BaseModel):
    """Quality control evaluation result for a generated asset."""

    passed: bool = Field(
        description="True if the asset meets minimum quality threshold (score >= 70)"
    )
    score: int = Field(
        ge=0,
        le=100,
        description="Quality score from 0-100. 70+ is considered passing.",
    )
    issues: list[str] = Field(
        default_factory=list,
        description="List of specific problems found with the asset",
    )
    suggestions: list[str] = Field(
        default_factory=list,
        description="List of actionable improvements to fix the issues",
    )


QC_SYSTEM_PROMPT = """You are a professional quality control specialist for video production.
Your role is to evaluate generated assets against their specifications.

You assess:
- Visual fidelity to the creative brief
- Technical quality (resolution, composition, lighting)
- Character consistency across shots
- Continuity and narrative coherence
- Production value and polish

Provide actionable feedback that helps improve the final output.
Be specific about issues and provide concrete suggestions for improvement."""


class QCAgent:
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

        self.asset_agent = Agent(
            model,
            system_prompt=QC_SYSTEM_PROMPT,
            output_type=QCResult,
            retries=3,
        )
        self.video_agent = Agent(
            model,
            system_prompt=QC_SYSTEM_PROMPT,
            output_type=QCResult,
            retries=3,
        )
        self.consistency_agent = Agent(
            model,
            system_prompt=QC_SYSTEM_PROMPT,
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
        timeout = settings.AI_AGENT_QC_TIMEOUT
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
    def _format_qc_preview(cls, value: Any) -> str | None:
        score = cls._value(value, "score")
        passed = cls._value(value, "passed")
        issues = cls._value(value, "issues")
        suggestions = cls._value(value, "suggestions")

        lines: list[str] = []
        if isinstance(score, int):
            lines.append(f"Score: {score}")
        if isinstance(passed, bool):
            lines.append("Status: pass" if passed else "Status: review needed")
        if isinstance(issues, list) and issues:
            lines.append(f"Issues: {', '.join(str(issue) for issue in issues[:3])}")
        if isinstance(suggestions, list) and suggestions:
            lines.append(f"Suggestions: {', '.join(str(item) for item in suggestions[:2])}")

        return "\n".join(lines) if lines else None

    async def evaluate_asset(
        self,
        image_url: str,
        specification: dict[str, Any],
        stream_handler: StreamHandler | None = None,
    ) -> QCResult:
        prompt = f"""Evaluate this generated asset against its specification.

Image URL: {image_url}

Specification:
{specification}

Evaluate based on:
1. Visual elements match the specification (characters, setting, props)
2. Composition and framing quality
3. Lighting and color consistency with the visual tone
4. Technical quality (resolution, clarity, artifacts)
5. Overall production value

Return a QCResult with:
- passed: True if meets minimum quality threshold
- score: 0-100 quality score
- issues: List of specific problems found
- suggestions: List of actionable improvements"""

        try:
            return await self._run_streamed_output(
                self.asset_agent,
                prompt,
                stream_handler=stream_handler,
                preview_formatter=self._format_qc_preview,
            )
        except ValidationError as e:
            logger.error(
                "qc.validation_failed",
                extra={
                    "stage": "evaluate_asset",
                    **summarize_validation_errors(
                        [
                            {
                                "field": ".".join(str(p) for p in error.get("loc", [])),
                                "received": repr(error.get("input"))[:500],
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
                "QC evaluate_asset failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def evaluate_asset_with_vision(
        self,
        image_url: str,
        specification: dict[str, Any],
    ) -> QCResult:
        """
        Evaluate an image asset using vision capabilities.

        Args:
            image_url: URL of the image to evaluate
            specification: Specification to evaluate against

        Returns:
            QCResult with evaluation results
        """
        service = await get_ai_service()

        prompt = f"""Evaluate this generated image against its specification.

Specification:
{json.dumps(specification, indent=2)}

Analyze:
1. How well does the image match the specification?
2. Visual quality (lighting, composition, clarity)
3. Any artifacts or issues
4. Production readiness

Respond with a JSON object containing:
- passed: boolean (true if score >= 70)
- score: number between 0-100
- issues: array of specific problems
- suggestions: array of improvements"""

        max_parse_retries = 2
        last_parse_error: Exception | None = None

        for attempt in range(max_parse_retries + 1):
            try:
                current_prompt = prompt
                if attempt > 0:
                    current_prompt = (
                        prompt
                        + "\n\nIMPORTANT: Your previous response was not valid JSON. "
                        "You MUST respond with ONLY a valid JSON object matching the schema above, "
                        "with no additional text or explanation."
                    )

                response = await service.chat_with_vision(
                    prompt=current_prompt,
                    images=[image_url],
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "qc_result",
                            "schema": QCResult.model_json_schema(),
                        },
                    },
                )

                if response.text:
                    try:
                        data = json.loads(response.text)
                        return QCResult(**data)
                    except (json.JSONDecodeError, ValidationError) as e:
                        last_parse_error = e
                        logger.warning(
                            "QC vision response parse failed (attempt %d/%d)",
                            attempt + 1,
                            max_parse_retries + 1,
                            extra={
                                "error": str(e),
                                "response_preview": (response.text or "")[:200],
                            },
                        )
                        if attempt < max_parse_retries:
                            continue
                        return QCResult(
                            passed=False,
                            score=0,
                            issues=["QC evaluation failed - response parse error"],
                            suggestions=["Manual review required"],
                        )
                else:
                    return QCResult(
                        passed=False,
                        score=0,
                        issues=["Empty QC response"],
                        suggestions=[],
                    )
            except Exception as exc:
                logger.warning(
                    "Vision QC failed, asset requires manual review", extra={"error": str(exc)}
                )
                return QCResult(
                    passed=False,
                    score=0,
                    issues=["QC evaluation failed - vision service unavailable"],
                    suggestions=["Manual review required - automated QC could not be completed"],
                )

        # Should not reach here, but fallback
        return QCResult(
            passed=False,
            score=0,
            issues=[
                f"QC evaluation failed after retries: {last_parse_error or 'unknown error'}"
            ],
            suggestions=["Manual review required"],
        )

    async def evaluate_video_clip(
        self,
        video_url: str,
        shot_definition: ShotDefinition,
        stream_handler: StreamHandler | None = None,
    ) -> QCResult:
        prompt = f"""Evaluate this video clip against its shot definition.

Video URL: {video_url}

Shot Definition:
- Shot ID: {shot_definition.shot_id}
- Shot Type: {shot_definition.shot_type}
- Duration: {shot_definition.duration_seconds}s
- Camera Movement: {shot_definition.camera_movement}
- Characters Present: {shot_definition.characters_present}
- Location: {shot_definition.location_id}
- Action: {shot_definition.action_description}
- Dialogue: {[d.model_dump() for d in shot_definition.dialogue]}
- Emotional Beat: {shot_definition.emotional_beat}

Evaluate based on:
1. Action matches the description
2. Camera work matches shot type and movement
3. Duration is appropriate
4. Character positioning and blocking
5. Emotional tone alignment
6. Technical quality (smoothness, artifacts, audio sync)

Return a QCResult with:
- passed: True if meets minimum quality threshold
- score: 0-100 quality score
- issues: List of specific problems found
- suggestions: List of actionable improvements"""

        try:
            return await self._run_streamed_output(
                self.video_agent,
                prompt,
                stream_handler=stream_handler,
                preview_formatter=self._format_qc_preview,
            )
        except ValidationError as e:
            logger.error(
                "qc.validation_failed",
                extra={
                    "stage": "evaluate_video_clip",
                    **summarize_validation_errors(
                        [
                            {
                                "field": ".".join(str(p) for p in error.get("loc", [])),
                                "received": repr(error.get("input"))[:500],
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
                "QC evaluate_video_clip failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def check_character_consistency(
        self, reference_url: str, generated_url: str, stream_handler: StreamHandler | None = None
    ) -> float:
        prompt = f"""Compare these two images for character consistency.

Reference Image: {reference_url}
Generated Image: {generated_url}

Analyze:
1. Facial features match (eyes, nose, mouth, face shape)
2. Hair consistency (color, style, length)
3. Skin tone and texture
4. Body type and posture
5. Costume details (if visible)

Return a similarity score between 0.0 and 1.0:
- 1.0: Perfect match
- 0.8-0.9: High consistency, minor variations
- 0.6-0.7: Acceptable consistency, noticeable differences
- 0.4-0.5: Poor consistency, significant differences
- 0.0-0.3: Inconsistent, major discrepancies

Only return the numeric score."""

        try:
            raw_output = await self._run_streamed_output(
                self.consistency_agent,
                prompt,
                stream_handler=stream_handler,
                text_stream=True,
            )
            try:
                return float(str(raw_output).strip())
            except (ValueError, TypeError) as e:
                logger.warning(
                    "QC consistency score parse failed",
                    extra={"output": str(raw_output)[:100], "error": str(e)},
                )
                return 0.0
        except ValidationError as e:
            logger.error(
                "qc.validation_failed",
                extra={
                    "stage": "check_character_consistency",
                    **summarize_validation_errors(
                        [
                            {
                                "field": ".".join(str(p) for p in error.get("loc", [])),
                                "received": repr(error.get("input"))[:500],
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
                "QC check_character_consistency failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def check_character_consistency_with_vision(
        self,
        reference_url: str,
        generated_url: str,
    ) -> float:
        """
        Check character consistency between reference and generated image using vision.

        Args:
            reference_url: URL of the reference character image
            generated_url: URL of the generated image to compare

        Returns:
            Similarity score between 0.0 and 1.0
        """
        service = await get_ai_service()

        prompt = """Compare these two images for character consistency.

First image is the REFERENCE character.
Second image is the GENERATED character.

Rate consistency from 0.0 to 1.0 where:
- 1.0 = Perfect match, identical person
- 0.8-0.9 = High consistency, minor variations acceptable
- 0.6-0.7 = Acceptable, noticeable but not critical differences
- 0.4-0.5 = Poor consistency, significant differences
- 0.0-0.3 = Different person or major discrepancies

Consider: face shape, eyes, nose, mouth, hair, skin tone, age, distinguishing marks.

Return ONLY the numeric score (e.g., "0.85")."""

        try:
            response = await service.chat_with_vision(
                prompt=prompt,
                images=[reference_url, generated_url],
            )

            try:
                text = (response.text or "").strip()
                # Use regex to extract the numeric score, ignoring conversational filler
                match = re.search(r"\b(0(?:\.\d+)?|1(?:\.0+)?)\b", text)
                if match:
                    return float(match.group(1))
                # Fallback: try the whole stripped text
                return float(text)
            except (ValueError, TypeError) as e:
                logger.warning(
                    "QC vision consistency score parse failed",
                    extra={"response": (response.text or "")[:100], "error": str(e)},
                )
                return 0.0
        except Exception as exc:
            logger.warning(
                "Vision QC failed, marking as degraded",
                extra={"error": str(exc)},
            )
            return 0.0
