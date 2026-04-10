from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.agents import IdeaDocument, IdeationAgent
from app.db import ChatRepository, get_project_repository
from app.pipeline.orchestrator import (
    get_pipeline_orchestrator,
    get_pipeline_status,
    start_pipeline_for_project,
)
from app.pipeline.phases import Phase
from app.pipeline.readiness import evaluate_pipeline_readiness, resolve_pipeline_scope
from app.utils.artifact_streaming import (
    SnapshotArtifactStreamHandler,
)
from app.utils.artifact_streaming import (
    make_snapshot_artifact_stream_handler as build_snapshot_artifact_stream_handler,
)
from app.utils.websocket import (
    PIPELINE_ERROR,
    emit_artifact_complete,
    emit_artifact_delta,
    emit_artifact_upsert,
    emit_pipeline_event,
    emit_processing_log,
)

logger = logging.getLogger(__name__)


def make_snapshot_artifact_stream_handler(
    *,
    project_id: str,
    artifact_id: str,
    phase: str,
    title: str,
) -> SnapshotArtifactStreamHandler:
    return build_snapshot_artifact_stream_handler(
        project_id=project_id,
        artifact_id=artifact_id,
        phase=phase,
        title=title,
        emit_artifact_delta=emit_artifact_delta,
        emit_artifact_upsert=emit_artifact_upsert,
    )


class IdeationChatResult(BaseModel):
    assistant_content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class IdeationChatService:
    def __init__(self, chat_repo: ChatRepository):
        self.chat_repo = chat_repo
        self.agent: IdeationAgent | None = None

    def _get_agent(self) -> IdeationAgent:
        if self.agent is None:
            self.agent = IdeationAgent()
        return self.agent

    async def process_message(self, project_id: UUID, user_content: str) -> IdeationChatResult:
        project_id_str = str(project_id)
        orchestrator = get_pipeline_orchestrator()
        context = await orchestrator.get_context(project_id)
        if not isinstance(context, dict):
            context = {}

        await emit_processing_log(
            project_id_str,
            "info",
            "User message received for ideation processing",
            {
                "message_length": len(user_content),
                "has_existing_idea_document": bool(context.get("idea_document")),
            },
        )

        try:
            agent = self._get_agent()
            initial_idea = str(context.get("initial_idea") or "").strip() or user_content
            idea_doc_data = context.get("idea_document")
            pending_questions = context.get("pending_questions") or []

            if not idea_doc_data:
                logger.info("Ideation: analyzing initial idea for project %s", project_id_str)
                await emit_processing_log(
                    project_id_str,
                    "info",
                    "Analyzing initial idea",
                    {"project_id": project_id_str},
                )
                # Stream analysis to WebSocket via artifact events
                analysis_artifact_id = f"artifact:chat:analysis:{project_id_str[:8]}"
                await emit_artifact_upsert(
                    project_id_str,
                    {
                        "id": analysis_artifact_id,
                        "phase": "ideation",
                        "title": "Analyzing your idea...",
                        "status": "generating",
                        "artifact_kind": "text",
                    },
                )

                idea_doc = await agent.analyze_idea(
                    initial_idea,
                    stream_handler=make_snapshot_artifact_stream_handler(
                        project_id=project_id_str,
                        artifact_id=analysis_artifact_id,
                        phase="ideation",
                        title="Analyzing your idea...",
                    ),
                )
                await emit_artifact_complete(
                    project_id_str,
                    analysis_artifact_id,
                    {
                        "title": "Idea Analysis",
                        "status": "complete",
                    },
                )
                logger.info("Ideation: initial analysis complete for project %s", project_id_str)
            else:
                idea_doc = IdeaDocument(**idea_doc_data)
                logger.info(
                    "Ideation: updating idea document for project %s "
                    "(confidence=%.2f, pending_qs=%d)",
                    project_id_str,
                    idea_doc.total_confidence,
                    len(pending_questions),
                )
                await emit_processing_log(
                    project_id_str,
                    "info",
                    "Updating idea document from latest user response",
                    {
                        "pending_questions": len(pending_questions),
                        "total_confidence": idea_doc.total_confidence,
                    },
                )
                # Stream update to WebSocket
                update_artifact_id = f"artifact:chat:update:{project_id_str[:8]}"
                await emit_artifact_upsert(
                    project_id_str,
                    {
                        "id": update_artifact_id,
                        "phase": "ideation",
                        "title": "Refining your idea...",
                        "status": "generating",
                        "artifact_kind": "text",
                    },
                )

                idea_doc = await agent.update_idea_document(
                    idea_doc,
                    user_content,
                    stream_handler=make_snapshot_artifact_stream_handler(
                        project_id=project_id_str,
                        artifact_id=update_artifact_id,
                        phase="ideation",
                        title="Refining your idea...",
                    ),
                )
                await emit_artifact_complete(
                    project_id_str,
                    update_artifact_id,
                    {
                        "title": "Idea Update",
                        "status": "complete",
                    },
                )

            passed, gaps = await agent.check_confidence(idea_doc)
            logger.info(
                "Ideation: confidence check for project %s — passed=%s, total=%.2f, gaps=%s",
                project_id_str,
                passed,
                idea_doc.total_confidence,
                list(gaps.keys()),
            )

            base_context = {
                "initial_idea": initial_idea,
                "idea_document": idea_doc.model_dump(),
                "conversation_history": await self._conversation_history(project_id),
                "updated_at": datetime.now(UTC).isoformat(),
            }

            if not passed:
                # Stream questions generation to WebSocket
                questions_artifact_id = f"artifact:chat:questions:{project_id_str[:8]}"
                await emit_artifact_upsert(
                    project_id_str,
                    {
                        "id": questions_artifact_id,
                        "phase": "ideation",
                        "title": "Preparing clarification questions...",
                        "status": "generating",
                        "artifact_kind": "text",
                    },
                )

                questions = await agent.generate_questions(
                    idea_doc,
                    max_questions=5,
                    stream_handler=make_snapshot_artifact_stream_handler(
                        project_id=project_id_str,
                        artifact_id=questions_artifact_id,
                        phase="ideation",
                        title="Preparing clarification questions...",
                    ),
                )
                await emit_artifact_complete(
                    project_id_str,
                    questions_artifact_id,
                    {
                        "title": "Clarification Questions",
                        "status": "complete",
                    },
                )
                question_payload = [q.model_dump() for q in questions]
                base_context["pending_questions"] = question_payload
                await orchestrator.update_context(project_id, base_context)

                lines = []
                for idx, q in enumerate(questions):
                    lines.append(f"{idx + 1}. {q.question}")
                    for opt in q.options:
                        lines.append(f"   • {opt}")
                    lines.append("")  # blank line between questions
                question_text = "\n".join(lines).rstrip()

                assistant_content = (
                    "I need a bit more clarity before starting production. "
                    "Please answer the following (you can pick from the suggestions "
                    "or provide your own):\n\n"
                    f"{question_text}"
                )

                await emit_processing_log(
                    project_id_str,
                    "info",
                    "Clarification required before pipeline start",
                    {
                        "total_confidence": idea_doc.total_confidence,
                        "gap_dimensions": list(gaps.keys()),
                        "questions": len(question_payload),
                    },
                )

                return IdeationChatResult(
                    assistant_content=assistant_content,
                    metadata={
                        "type": "clarification_required",
                        "questions": question_payload,
                        "total_confidence": idea_doc.total_confidence,
                        "gaps": gaps,
                    },
                )

            # Stream creative brief generation to WebSocket
            brief_artifact_id = f"artifact:chat:brief:{project_id_str[:8]}"
            await emit_artifact_upsert(
                project_id_str,
                {
                    "id": brief_artifact_id,
                    "phase": "ideation",
                    "title": "Drafting creative brief...",
                    "status": "generating",
                    "artifact_kind": "text",
                },
            )

            brief = await agent.generate_creative_brief(
                idea_doc,
                stream_handler=make_snapshot_artifact_stream_handler(
                    project_id=project_id_str,
                    artifact_id=brief_artifact_id,
                    phase="ideation",
                    title="Drafting creative brief...",
                ),
            )
            await emit_artifact_complete(
                project_id_str,
                brief_artifact_id,
                {
                    "title": "Creative Brief",
                    "status": "complete",
                },
            )
            logger.info("Ideation: creative brief generated for project %s", project_id_str)
            base_context["creative_brief"] = brief.model_dump()
            base_context["pending_questions"] = []
            await orchestrator.update_context(project_id, base_context)

            project_repo = get_project_repository()
            project = await project_repo.get_by_id(project_id)
            target_stage, skip_audio, qc_required, require_approval = resolve_pipeline_scope(
                project.get("user_preferences") if isinstance(project, dict) else None
            )
            readiness = evaluate_pipeline_readiness(
                project_id=project_id,
                target_stage=target_stage,
                skip_audio=skip_audio,
                qc_required=qc_required,
                require_approval=require_approval,
            )
            if not readiness.ready:
                readiness_payload = readiness.model_dump(mode="json")
                await emit_processing_log(
                    project_id_str,
                    "warning",
                    (
                        "Creative brief is ready, but pipeline start is blocked by "
                        "environment readiness"
                    ),
                    readiness_payload,
                )
                return IdeationChatResult(
                    assistant_content=(
                        "The creative brief is ready, but pipeline start is blocked until the "
                        "video generation environment is configured."
                    ),
                    metadata={
                        "type": "brief_ready_blocked",
                        "total_confidence": idea_doc.total_confidence,
                        "creative_brief": brief.model_dump(),
                        "pipeline_started": False,
                        "pipeline_readiness": readiness_payload,
                    },
                )

            started_pipeline = await self._start_pipeline_if_needed(project_id, base_context)
            logger.info(
                "Ideation: pipeline start result=%s for project %s",
                started_pipeline,
                project_id_str,
            )
            await emit_processing_log(
                project_id_str,
                "info",
                "Creative brief finalized",
                {
                    "total_confidence": idea_doc.total_confidence,
                    "pipeline_started": started_pipeline,
                },
            )

            return IdeationChatResult(
                assistant_content=(
                    "Great, I have enough clarity now. "
                    + (
                        (
                            "I started pipeline processing and you'll see "
                            "live updates in the dashboard."
                        )
                        if started_pipeline
                        else "Pipeline is already active, continuing with current processing state."
                    )
                ),
                metadata={
                    "type": "brief_ready",
                    "total_confidence": idea_doc.total_confidence,
                    "creative_brief": brief.model_dump(),
                    "pipeline_started": started_pipeline,
                },
            )
        except Exception as exc:
            logger.exception(
                "Ideation processing failed",
                extra={"project_id": project_id_str},
            )
            await emit_processing_log(
                project_id_str,
                "error",
                "Ideation processing failed",
                {"error": str(exc)},
            )
            await emit_pipeline_event(
                project_id_str,
                PIPELINE_ERROR,
                {
                    "error": str(exc),
                    "phase": "ideation",
                    "recoverable": True,
                    "message": f"AI processing error: {exc}",
                },
            )
            return IdeationChatResult(
                assistant_content=(
                    f"Sorry, I encountered an error while processing your idea: {exc}\n\n"
                    "Please try sending your message again. If the problem persists, "
                    "check that the AI service is running and properly configured."
                ),
                metadata={
                    "type": "error",
                    "error": str(exc),
                },
            )

    async def _conversation_history(self, project_id: UUID) -> list[dict[str, Any]]:
        rows = await self.chat_repo.get_conversation_context(project_id, limit=20)
        history: list[dict[str, Any]] = []
        for row in rows:
            role = str(row.get("role") or "assistant")
            content = str(row.get("content") or "")
            if not content:
                continue
            metadata = row.get("metadata")
            entry: dict[str, Any] = {"role": role, "content": content}
            if isinstance(metadata, dict) and metadata:
                entry["metadata"] = metadata
            history.append(entry)
        return history

    async def _start_pipeline_if_needed(self, project_id: UUID, context: dict[str, Any]) -> bool:
        status = await get_pipeline_status(project_id)
        if status:
            if status.status == "running":
                return False
            if status.status in {"checkpoint", "paused"}:
                try:
                    await get_pipeline_orchestrator().resume_pipeline(project_id)
                except (ValueError, RuntimeError) as exc:
                    if "already running" in str(exc).lower():
                        logger.debug(
                            "Pipeline already running (concurrent resume)",
                            extra={"project_id": str(project_id)},
                        )
                        return False
                    raise
                return True

        try:
            await start_pipeline_for_project(
                project_id,
                initial_idea=str(context.get("initial_idea") or ""),
                context=context,
                start_phase=Phase.SCRIPT_GENERATION,
            )
        except (ValueError, RuntimeError) as exc:
            if "already running" in str(exc).lower():
                logger.debug(
                    "Pipeline already running (concurrent start)",
                    extra={"project_id": str(project_id)},
                )
                return False
            raise
        return True
