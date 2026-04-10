import asyncio
import logging
from collections.abc import Awaitable, Callable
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
from app.utils.logger import summarize_validation_errors

logger = logging.getLogger(__name__)
StreamHandler = Callable[[str], Awaitable[None]]
PreviewFormatter = Callable[[Any], str | None]
VALIDATION_INPUT_LOG_LIMIT = 4000


def _truncate_validation_input(value: Any) -> str:
    return repr(value)[:VALIDATION_INPUT_LOG_LIMIT]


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
            retries=3,
        )
        self.question_agent = Agent(
            model,
            system_prompt=IDEATION_SYSTEM_PROMPT,
            output_type=list[ClarificationQuestion],
            retries=3,
        )
        self.brief_agent = Agent(
            model,
            system_prompt=IDEATION_SYSTEM_PROMPT,
            output_type=CreativeBrief,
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
        timeout = settings.AI_AGENT_IDEATION_TIMEOUT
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
    def _format_idea_document_preview(cls, value: Any) -> str | None:
        summary = str(
            cls._value(value, "creative_summary") or cls._value(value, "raw_idea") or ""
        ).strip()
        if not summary:
            return None

        lines = [summary]
        confidence = cls._value(value, "total_confidence")
        if isinstance(confidence, (int, float)):
            lines.append(f"Confidence: {float(confidence):.2f}")

        dimension_scores = cls._value(value, "dimension_scores")
        if isinstance(dimension_scores, dict):
            weak_dims = [
                str(dim)
                for dim, score in dimension_scores.items()
                if isinstance(score, (int, float))
                and score < settings.IDEATION_CONFIDENCE_THRESHOLD
            ]
            if weak_dims:
                lines.append(f"Needs clarity: {', '.join(weak_dims[:4])}")

        return "\n".join(lines)

    @classmethod
    def _format_questions_preview(cls, value: Any) -> str | None:
        if not isinstance(value, list) or not value:
            return "Generating clarification questions..."

        lines: list[str] = []
        for index, question in enumerate(value[:3], start=1):
            question_text = str(cls._value(question, "question") or "").strip()
            if question_text:
                lines.append(f"{index}. {question_text}")

        return "\n".join(lines) if lines else None

    @classmethod
    def _format_creative_brief_preview(cls, value: Any) -> str | None:
        title = str(cls._value(value, "title") or "").strip()
        logline = str(cls._value(value, "logline") or "").strip()

        lines = [part for part in (title, logline) if part]
        characters = cls._value(value, "main_characters")
        if isinstance(characters, list) and characters:
            lines.append(f"Characters: {len(characters)}")

        target_duration = cls._value(value, "target_duration")
        if isinstance(target_duration, (int, float)):
            lines.append(f"Target duration: {int(target_duration)}s")

        return "\n".join(lines) if lines else None

    async def analyze_idea(
        self, idea: str, stream_handler: StreamHandler | None = None
    ) -> IdeaDocument:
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
            idea_doc = await self._run_streamed_output(
                self.agent,
                prompt,
                stream_handler=stream_handler,
                preview_formatter=self._format_idea_document_preview,
            )
            logger.info(
                "Idea analysis completed",
                extra={"total_confidence": idea_doc.total_confidence},
            )
            return idea_doc
        except asyncio.TimeoutError:
            logger.error(
                "Idea analysis timed out",
                extra={"timeout": settings.AI_AGENT_IDEATION_TIMEOUT},
            )
            raise
        except ValidationError as e:
            logger.error(
                "ideation.validation_failed",
                extra={
                    "stage": "analyze_idea",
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
                "Ideation analyze_idea failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def generate_questions(
        self,
        idea_doc: IdeaDocument,
        max_questions: int = 5,
        stream_handler: StreamHandler | None = None,
    ) -> list[ClarificationQuestion]:
        threshold = settings.IDEATION_CONFIDENCE_THRESHOLD
        low_confidence_dims = [
            dim for dim, score in idea_doc.dimension_scores.items() if score < threshold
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
            questions = await self._run_streamed_output(
                self.question_agent,
                prompt,
                stream_handler=stream_handler,
                preview_formatter=self._format_questions_preview,
            )
            questions = questions[:max_questions]
            logger.info(
                "Clarification questions generated",
                extra={"question_count": len(questions)},
            )
            return questions
        except asyncio.TimeoutError:
            logger.error(
                "Question generation timed out",
                extra={"timeout": settings.AI_AGENT_IDEATION_TIMEOUT},
            )
            raise
        except ValidationError as e:
            logger.error(
                "ideation.validation_failed",
                extra={
                    "stage": "generate_questions",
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
                "Ideation generate_questions failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def update_idea_document(
        self,
        idea_doc: IdeaDocument,
        user_response: str,
        stream_handler: StreamHandler | None = None,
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
            updated_doc = await self._run_streamed_output(
                self.agent,
                prompt,
                stream_handler=stream_handler,
                preview_formatter=self._format_idea_document_preview,
            )
            logger.info(
                "Idea document updated",
                extra={"total_confidence": updated_doc.total_confidence},
            )
            return updated_doc
        except asyncio.TimeoutError:
            logger.error(
                "Idea document update timed out",
                extra={"timeout": settings.AI_AGENT_IDEATION_TIMEOUT},
            )
            raise
        except ValidationError as e:
            logger.error(
                "ideation.validation_failed",
                extra={
                    "stage": "update_idea_document",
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
                "Ideation update_idea_document failed",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def check_confidence(self, idea_doc: IdeaDocument) -> tuple[bool, dict]:
        threshold = settings.IDEATION_CONFIDENCE_THRESHOLD
        dimension_minimum = 0.5  # PRD: no single dimension may score below 50%
        passed = idea_doc.total_confidence >= threshold
        gaps = {dim: score for dim, score in idea_doc.dimension_scores.items() if score < threshold}
        # PRD requirement: individual dimensions must each meet the minimum threshold
        below_minimum = {
            dim: score
            for dim, score in idea_doc.dimension_scores.items()
            if score < dimension_minimum
        }
        if below_minimum:
            passed = False
            gaps.update(below_minimum)
        return passed, gaps

    async def generate_creative_brief(
        self, idea_doc: IdeaDocument, stream_handler: StreamHandler | None = None
    ) -> CreativeBrief:
        logger.info(
            "Generating creative brief",
            extra={"total_confidence": idea_doc.total_confidence},
        )

        # Include key excerpts from conversation history for richer context
        conversation_excerpts = ""
        if idea_doc.clarifications:
            excerpts = []
            for qa in idea_doc.clarifications[:6]:
                q = qa.get("question", "")
                a = qa.get("answer", "")
                if q and a:
                    excerpts.append(f"  Q: {q}\n  A: {a}")
            if excerpts:
                conversation_excerpts = "\n\nConversation History (user's own words):\n" + "\n".join(
                    excerpts
                )

        prompt = f"""Generate a comprehensive creative brief from this idea document.

Idea Document:
- Raw Idea: {idea_doc.raw_idea}
- Clarifications: {idea_doc.clarifications}
- Creative Summary: {idea_doc.creative_summary}
- Dimension Scores: {idea_doc.dimension_scores}
- Total Confidence: {idea_doc.total_confidence}{conversation_excerpts}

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
            brief = await self._run_streamed_output(
                self.brief_agent,
                prompt,
                stream_handler=stream_handler,
                preview_formatter=self._format_creative_brief_preview,
            )
            logger.info(
                "Creative brief generated",
                extra={"title": brief.title, "characters": len(brief.main_characters)},
            )
            return brief
        except asyncio.TimeoutError:
            logger.error(
                "Creative brief generation timed out",
                extra={"timeout": settings.AI_AGENT_IDEATION_TIMEOUT},
            )
            raise
        except ValidationError as e:
            logger.error(
                "ideation.validation_failed",
                extra={
                    "stage": "generate_creative_brief",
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
                "Ideation generate_creative_brief failed",
                extra={"error_type": type(e).__name__},
            )
            raise
