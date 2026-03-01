import json
import logging
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.core.config import settings
from app.models import ShotDefinition
from app.services.ai_provider_service import get_ai_service

logger = logging.getLogger(__name__)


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
            retries=2,
        )
        self.video_agent = Agent(
            model,
            system_prompt=QC_SYSTEM_PROMPT,
            output_type=QCResult,
            retries=2,
        )
        self.consistency_agent = Agent(
            model,
            system_prompt=QC_SYSTEM_PROMPT,
        )

    async def evaluate_asset(self, image_url: str, specification: dict[str, Any]) -> QCResult:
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
            result = await self.asset_agent.run(prompt)
            return result.output
        except ValidationError as e:
            for error in e.errors():
                logger.error(
                    "QC evaluate_asset validation error",
                    extra={
                        "field": ".".join(str(p) for p in error.get("loc", [])),
                        "error_type": error.get("type"),
                        "message": error.get("msg"),
                        "received": repr(error.get("input"))[:500],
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

        try:
            response = await service.chat_with_vision(
                prompt=prompt,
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
                    logger.warning(
                        "QC vision response parse failed",
                        extra={
                            "error": str(e),
                            "response_preview": (response.text or "")[:200],
                        },
                    )
        except Exception as e:
            logger.warning(
                "QC vision evaluation failed, falling back to text",
                extra={"error_type": type(e).__name__, "error": str(e)},
            )

        # Fallback to text-based evaluation
        return await self.evaluate_asset(image_url, specification)

    async def evaluate_video_clip(
        self, video_url: str, shot_definition: ShotDefinition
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
            result = await self.video_agent.run(prompt)
            return result.output
        except ValidationError as e:
            for error in e.errors():
                logger.error(
                    "QC evaluate_video_clip validation error",
                    extra={
                        "field": ".".join(str(p) for p in error.get("loc", [])),
                        "error_type": error.get("type"),
                        "message": error.get("msg"),
                        "received": repr(error.get("input"))[:500],
                    },
                )
            raise
        except Exception as e:
            logger.exception(
                "QC evaluate_video_clip failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def check_character_consistency(self, reference_url: str, generated_url: str) -> float:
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
            result = await self.consistency_agent.run(prompt)
            try:
                return float(str(result.output).strip())
            except (ValueError, TypeError) as e:
                logger.warning(
                    "QC consistency score parse failed",
                    extra={"output": str(result.output)[:100], "error": str(e)},
                )
                return 0.0
        except ValidationError as e:
            for error in e.errors():
                logger.error(
                    "QC check_character_consistency validation error",
                    extra={
                        "field": ".".join(str(p) for p in error.get("loc", [])),
                        "error_type": error.get("type"),
                        "message": error.get("msg"),
                        "received": repr(error.get("input"))[:500],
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
                return float((response.text or "").strip())
            except (ValueError, TypeError) as e:
                logger.warning(
                    "QC vision consistency score parse failed",
                    extra={"response": (response.text or "")[:100], "error": str(e)},
                )
                return 0.0
        except Exception as e:
            logger.warning(
                "QC vision consistency check failed, falling back to text",
                extra={"error_type": type(e).__name__, "error": str(e)},
            )
            # Fall back to text-based evaluation
            return await self.check_character_consistency(reference_url, generated_url)
