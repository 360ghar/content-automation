from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.pipeline.phases import Phase, PipelineStage
from app.pipeline.readiness import PipelineReadinessBlocker, PipelineReadinessReport
from app.services.ideation_chat_service import IdeationChatService


def _run(coro):
    return asyncio.run(coro)


class _FakeChatRepository:
    async def get_conversation_context(self, _project_id, limit: int = 20):
        _ = limit
        return []


def test_start_pipeline_if_needed_resumes_checkpoint_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = IdeationChatService(_FakeChatRepository())
    project_id = uuid4()
    resumed: list = []
    started: list = []

    class _FakeOrchestrator:
        async def resume_pipeline(self, value) -> None:
            resumed.append(value)

    async def fake_get_pipeline_status(_project_id):
        return SimpleNamespace(status="checkpoint")

    async def fake_start_pipeline_for_project(*args, **kwargs) -> None:
        started.append((args, kwargs))

    monkeypatch.setattr(
        "app.services.ideation_chat_service.get_pipeline_status",
        fake_get_pipeline_status,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.get_pipeline_orchestrator",
        lambda: _FakeOrchestrator(),
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.start_pipeline_for_project",
        fake_start_pipeline_for_project,
    )

    result = _run(service._start_pipeline_if_needed(project_id, {"initial_idea": "seed"}))

    assert result is True
    assert resumed == [project_id]
    assert started == []


def test_start_pipeline_if_needed_starts_at_script_generation_after_chat_ideation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = IdeationChatService(_FakeChatRepository())
    project_id = uuid4()
    started: list[tuple[tuple[object, ...], dict[str, object]]] = []

    async def fake_get_pipeline_status(_project_id):
        return None

    async def fake_start_pipeline_for_project(*args, **kwargs) -> None:
        started.append((args, kwargs))

    monkeypatch.setattr(
        "app.services.ideation_chat_service.get_pipeline_status",
        fake_get_pipeline_status,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.start_pipeline_for_project",
        fake_start_pipeline_for_project,
    )

    result = _run(
        service._start_pipeline_if_needed(
            project_id,
            {
                "initial_idea": "seed",
                "idea_document": {"raw_idea": "seed"},
                "creative_brief": {"title": "A brief"},
            },
        )
    )

    assert result is True
    assert started == [
        (
            (project_id,),
            {
                "initial_idea": "seed",
                "context": {
                    "initial_idea": "seed",
                    "idea_document": {"raw_idea": "seed"},
                    "creative_brief": {"title": "A brief"},
                },
                "start_phase": Phase.SCRIPT_GENERATION,
            },
        )
    ]


def test_conversation_history_preserves_structured_metadata() -> None:
    project_id = uuid4()

    class _MetadataChatRepository(_FakeChatRepository):
        async def get_conversation_context(self, _project_id, limit: int = 20):
            _ = (_project_id, limit)
            return [
                {
                    "role": "assistant",
                    "content": "I need more detail.",
                    "metadata": {
                        "type": "clarification_required",
                        "questions": [{"question": "Audience?", "options": ["Founders"]}],
                    },
                },
                {
                    "role": "user",
                    "content": "Founders.",
                    "metadata": {},
                },
            ]

    service = IdeationChatService(_MetadataChatRepository())

    history = _run(service._conversation_history(project_id))

    assert history == [
        {
            "role": "assistant",
            "content": "I need more detail.",
            "metadata": {
                "type": "clarification_required",
                "questions": [{"question": "Audience?", "options": ["Founders"]}],
            },
        },
        {
            "role": "user",
            "content": "Founders.",
        },
    ]


def test_process_message_returns_brief_ready_blocked_when_pipeline_is_not_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = IdeationChatService(_FakeChatRepository())
    project_id = uuid4()
    updated_contexts: list[dict[str, object]] = []
    started: list[tuple[tuple[object, ...], dict[str, object]]] = []

    class _FakeBrief:
        def model_dump(self, mode: str = "python") -> dict[str, object]:
            _ = mode
            return {"title": "Moonlit Launch Brief"}

    class _FakeAgent:
        async def update_idea_document(self, idea_doc, user_content, stream_handler=None):
            _ = (idea_doc, user_content, stream_handler)
            return SimpleNamespace(
                raw_idea="Need a launch video",
                creative_summary="Need a launch video",
                total_confidence=0.92,
                model_dump=lambda: {
                    "raw_idea": "Need a launch video",
                    "creative_summary": "Need a launch video",
                    "total_confidence": 0.92,
                },
            )

        async def check_confidence(self, idea_doc):
            _ = idea_doc
            return True, {}

        async def generate_creative_brief(self, idea_doc, stream_handler=None):
            _ = (idea_doc, stream_handler)
            return _FakeBrief()

    class _FakeOrchestrator:
        async def get_context(self, _project_id):
            return {
                "initial_idea": "Need a launch video",
                "idea_document": {
                    "raw_idea": "Need a launch video",
                    "creative_summary": "Need a launch video",
                    "total_confidence": 0.85,
                },
                "pending_questions": [],
            }

        async def update_context(self, _project_id, context):
            updated_contexts.append(context)

    class _FakeProjectRepository:
        async def get_by_id(self, _project_id):
            return {
                "id": str(project_id),
                "user_preferences": {
                    "target_stage": "assembly",
                    "skip_audio": True,
                },
            }

    async def fake_get_pipeline_status(_project_id):
        return None

    async def fake_start_pipeline_for_project(*args, **kwargs) -> None:
        started.append((args, kwargs))

    async def _noop_async(*_args, **_kwargs) -> None:
        return None

    service.agent = _FakeAgent()
    monkeypatch.setattr(
        "app.services.ideation_chat_service.emit_processing_log",
        _noop_async,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.emit_pipeline_event",
        _noop_async,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.emit_artifact_upsert",
        _noop_async,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.emit_artifact_complete",
        _noop_async,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.get_pipeline_orchestrator",
        lambda: _FakeOrchestrator(),
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.get_project_repository",
        lambda: _FakeProjectRepository(),
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.get_pipeline_status",
        fake_get_pipeline_status,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.start_pipeline_for_project",
        fake_start_pipeline_for_project,
    )
    monkeypatch.setattr(
        "app.services.ideation_chat_service.evaluate_pipeline_readiness",
        lambda **_kwargs: PipelineReadinessReport(
            ready=False,
            target_stage=PipelineStage.ASSEMBLY,
            skip_audio=True,
            qc_required=False,
            require_approval=False,
            blockers=[
                PipelineReadinessBlocker(
                    code="missing_video_provider",
                    stage=PipelineStage.VIDEOS,
                    message="No video provider configured.",
                )
            ],
            recommended_scope={
                "target_stage": PipelineStage.IMAGES.value,
                "skip_audio": True,
                "qc_required": False,
                "require_approval": False,
            },
        ),
    )

    result = _run(service.process_message(project_id, "Make it dreamy and premium."))

    assert updated_contexts
    assert result.metadata["type"] == "brief_ready_blocked"
    assert result.metadata["pipeline_readiness"]["ready"] is False
    assert result.metadata["pipeline_readiness"]["blockers"][0]["code"] == "missing_video_provider"
    assert started == []
