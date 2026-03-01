import asyncio
import logging
from typing import Any

from pydantic import ValidationError
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.agents.schemas import (
    IDEATION_SYSTEM_PROMPT,
    ClarificationQuestion,
    CreativeBrief,
    IdeaDocument,
)
from app.core.config import settings

logger = logging.getLogger(__name__)


class IdeationAgent:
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

        self.agent = Agent(
            model,
            system_prompt=IDEATION_SYSTEM_PROMPT,
            output_type=IdeaDocument,
            retries=2,
        )
        self.question_agent = Agent(
            model,
            system_prompt=IDEATION_SYSTEM_PROMPT,
            output_type=list[ClarificationQuestion],
            retries=2,
        )
        self.brief_agent = Agent(
            model,
            system_prompt=IDEATION_SYSTEM_PROMPT,
            output_type=CreativeBrief,
            retries=2,
        )

    async def analyze_idea(self, idea: str) -> IdeaDocument:
        logger.info("Starting idea analysis", extra={"idea_len": len(idea)})
        prompt = f"""Analyze this creative idea and provide an initial assessment.

Idea: {idea}

Create an IdeaDocument with:
1. The raw_idea as provided
2. An initial creative_summary (2-3 sentences capturing the essence)
3. Initial dimension_scores (0.0-1.0) based on how clear each dimension is from the idea
4. Calculate total_confidence as the average of all dimension scores

Score dimensions generously — if the idea implies something reasonable even without explicit
detail, score it 0.5-0.6 rather than 0.0. Only score below 0.3 for dimensions that are truly
absent or completely unclear from the idea. For example, if someone says "panda flying" you can
infer it's animated (technical ~0.5), has a character (characters ~0.5), has a fantastical tone
(tone ~0.5), etc.

Focus on identifying what's clear vs what needs clarification."""

        try:
            result = await asyncio.wait_for(
                self.agent.run(prompt),
                timeout=settings.AI_AGENT_CALL_TIMEOUT,
            )
            idea_doc = result.output
            logger.info(
                "Idea analysis completed",
                extra={"total_confidence": idea_doc.total_confidence},
            )
            return idea_doc
        except asyncio.TimeoutError:
            logger.error(
                "Idea analysis timed out",
                extra={"timeout": settings.AI_AGENT_CALL_TIMEOUT},
            )
            raise
        except ValidationError as e:
            for error in e.errors():
                logger.error(
                    "Ideation analyze_idea validation error",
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
                "Ideation analyze_idea failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def generate_questions(
        self, idea_doc: IdeaDocument, max_questions: int = 5
    ) -> list[ClarificationQuestion]:
        threshold = settings.IDEATION_CONFIDENCE_THRESHOLD
        low_confidence_dims = [
            dim for dim, score in idea_doc.dimension_scores.items()
            if score < threshold
        ]

        logger.info(
            "Generating clarification questions",
            extra={"low_confidence_dims": low_confidence_dims, "max_questions": max_questions},
        )

        prompt = f"""Based on this idea document, generate up to {max_questions} clarifying
questions.

Current Idea Document:
- Raw Idea: {idea_doc.raw_idea}
- Creative Summary: {idea_doc.creative_summary}
- Dimension Scores: {idea_doc.dimension_scores}

Dimensions that need clarification: {low_confidence_dims}

IMPORTANT: This is the user's main chance to provide all needed info in one go. Ask enough
questions to cover ALL weak dimensions so brainstorming can finish in 1-2 rounds total.

For each question you MUST:
1. Be specific and actionable
2. Target the dimension it's assigned to
3. Have a priority (1=high, 2=medium, 3=low) based on how critical it is
4. Provide 3-4 concrete suggested options in the "options" field — each option should be a
   short phrase with a brief explanation (e.g. "Pixar-style 3D animation — bright, polished,
   family-friendly"). These help the user answer quickly by picking or getting inspired."""

        try:
            result = await asyncio.wait_for(
                self.question_agent.run(prompt),
                timeout=settings.AI_AGENT_CALL_TIMEOUT,
            )
            questions = result.output[:max_questions]
            logger.info(
                "Clarification questions generated",
                extra={"question_count": len(questions)},
            )
            return questions
        except asyncio.TimeoutError:
            logger.error(
                "Question generation timed out",
                extra={"timeout": settings.AI_AGENT_CALL_TIMEOUT},
            )
            raise
        except ValidationError as e:
            for error in e.errors():
                logger.error(
                    "Ideation generate_questions validation error",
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
                "Ideation generate_questions failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def update_idea_document(
        self, idea_doc: IdeaDocument, user_response: str
    ) -> IdeaDocument:
        logger.info(
            "Updating idea document with user response",
            extra={"response_len": len(user_response)},
        )
        prompt = f"""Update the idea document based on the user's response.

Current Idea Document:
- Raw Idea: {idea_doc.raw_idea}
- Clarifications: {idea_doc.clarifications}
- Creative Summary: {idea_doc.creative_summary}
- Dimension Scores: {idea_doc.dimension_scores}

User's Response: {user_response}

Create an updated IdeaDocument that:
1. Adds this Q&A to clarifications
2. Updates the creative_summary to incorporate new information
3. Updates dimension_scores based on new clarity (increase scores where appropriate)
4. Recalculates total_confidence as the average"""

        try:
            result = await asyncio.wait_for(
                self.agent.run(prompt),
                timeout=settings.AI_AGENT_CALL_TIMEOUT,
            )
            updated_doc = result.output
            logger.info(
                "Idea document updated",
                extra={"total_confidence": updated_doc.total_confidence},
            )
            return updated_doc
        except asyncio.TimeoutError:
            logger.error(
                "Idea document update timed out",
                extra={"timeout": settings.AI_AGENT_CALL_TIMEOUT},
            )
            raise
        except ValidationError as e:
            for error in e.errors():
                logger.error(
                    "Ideation update_idea_document validation error",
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
                "Ideation update_idea_document failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def check_confidence(self, idea_doc: IdeaDocument) -> tuple[bool, dict]:
        threshold = settings.IDEATION_CONFIDENCE_THRESHOLD
        passed = idea_doc.total_confidence >= threshold
        gaps = {dim: score for dim, score in idea_doc.dimension_scores.items() if score < threshold}
        return passed, gaps

    async def generate_creative_brief(self, idea_doc: IdeaDocument) -> CreativeBrief:
        logger.info(
            "Generating creative brief",
            extra={"total_confidence": idea_doc.total_confidence},
        )
        prompt = f"""Generate a comprehensive creative brief from this idea document.

Idea Document:
- Raw Idea: {idea_doc.raw_idea}
- Clarifications: {idea_doc.clarifications}
- Creative Summary: {idea_doc.creative_summary}
- Dimension Scores: {idea_doc.dimension_scores}
- Total Confidence: {idea_doc.total_confidence}

Create a CreativeBrief with:
1. title: A compelling title for the project
2. logline: A one-sentence summary (25 words or less)
3. main_characters: List of main characters with name, role, and description
4. setting: Where and when the story takes place
5. three_act_structure: Brief outline of setup, confrontation, and resolution
6. visual_tone: Description of the visual style and mood
7. target_duration: Estimated duration in seconds (default 60)
8. technical_specs: Any technical requirements (resolution, frame rate, special effects, etc.)

Be specific and actionable - this brief will guide the entire production."""

        try:
            result = await asyncio.wait_for(
                self.brief_agent.run(prompt),
                timeout=settings.AI_AGENT_CALL_TIMEOUT,
            )
            brief = result.output
            logger.info(
                "Creative brief generated",
                extra={"title": brief.title, "characters": len(brief.main_characters)},
            )
            return brief
        except asyncio.TimeoutError:
            logger.error(
                "Creative brief generation timed out",
                extra={"timeout": settings.AI_AGENT_CALL_TIMEOUT},
            )
            raise
        except ValidationError as e:
            for error in e.errors():
                logger.error(
                    "Ideation generate_creative_brief validation error",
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
                "Ideation generate_creative_brief failed",
                extra={"error_type": type(e).__name__},
            )
            raise
