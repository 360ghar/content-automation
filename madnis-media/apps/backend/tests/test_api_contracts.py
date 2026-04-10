from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from app.api.routes import assets as asset_routes
from app.api.routes import pipeline as pipeline_routes
from app.core.rate_limit import rate_limiter
from app.pipeline.phases import Phase, PipelineStatus
from app.services.ideation_chat_service import IdeationChatResult

PNG_BYTES = b"\x89PNG\r\n\x1a\nstub-png"


def _signup_and_token(client: TestClient, email: str) -> str:
    response = client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "password123",
            "full_name": "Contract User",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def _create_project(client: TestClient, token: str, name: str = "Contract Project") -> str:
    response = client.post(
        "/projects",
        json={"name": name},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201, response.text
    project_id = response.json()["id"]
    UUID(project_id)
    return project_id


def test_project_create_exposes_default_config(client: TestClient) -> None:
    token = _signup_and_token(client, "project-default-config@example.com")

    response = client.post(
        "/projects",
        json={"name": "Default Config Project"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["config"] == {
        "aspect_ratio": "16:9",
        "target_resolution": "1080p",
        "frame_rate": 24,
        "target_stage": "assembly",
        "skip_audio": False,
        "qc_required": False,
        "require_approval": False,
        "target_duration": None,
    }


def test_project_default_config_endpoint_exposes_backend_defaults(client: TestClient) -> None:
    token = _signup_and_token(client, "project-default-config-endpoint@example.com")

    response = client.get(
        "/projects/default-config",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "config": {
            "aspect_ratio": "16:9",
            "target_resolution": "1080p",
            "frame_rate": 24,
            "target_stage": "assembly",
            "skip_audio": False,
            "qc_required": False,
            "require_approval": False,
            "target_duration": None,
        }
    }


def test_stream_chat_completion_includes_assistant_metadata(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _signup_and_token(client, "chat-stream-metadata@example.com")
    project_id = _create_project(client, token, "Metadata Project")

    async def fake_process_message(self, project_id: UUID, user_content: str) -> IdeationChatResult:
        _ = (self, project_id, user_content)
        return IdeationChatResult(
            assistant_content="Need a few answers first.",
            metadata={
                "type": "clarification_required",
                "questions": [{"question": "What style?", "options": ["Cinematic"]}],
            },
        )

    monkeypatch.setattr(
        "app.api.routes.chat.IdeationChatService.process_message",
        fake_process_message,
    )

    response = client.post(
        f"/projects/{project_id}/messages/stream",
        json={"content": "Make an ad"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text

    message_event = None
    for line in response.text.splitlines():
        if not line.startswith("data: "):
            continue
        payload = line[6:]
        if payload == "[DONE]":
            continue
        parsed = json.loads(payload)
        if parsed.get("type") == "message":
            message_event = parsed
            break

    assert message_event is not None
    assert message_event["message"]["metadata"]["type"] == "clarification_required"
    assert message_event["message"]["metadata"]["questions"][0]["question"] == "What style?"


def test_auth_signup_includes_frontend_compatible_session_payload(client: TestClient) -> None:
    response = client.post(
        "/auth/signup",
        json={
            "email": "frontend@example.com",
            "password": "password123",
            "full_name": "Frontend User",
        },
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["access_token"]
    assert payload["refresh_token"]
    assert payload["session"]["access_token"] == payload["access_token"]
    assert payload["session"]["refresh_token"] == payload["refresh_token"]
    assert payload["user"]["email"] == "frontend@example.com"


def test_auth_login_bootstraps_profile_and_returns_session_payload(client: TestClient) -> None:
    signup = client.post(
        "/auth/signup",
        json={
            "email": "login-bootstrap@example.com",
            "password": "password123",
            "full_name": "Bootstrap User",
        },
    )
    assert signup.status_code == 201, signup.text

    response = client.post(
        "/auth/login",
        json={
            "email": "login-bootstrap@example.com",
            "password": "password123",
        },
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["access_token"]
    assert payload["refresh_token"]
    assert payload["session"]["access_token"] == payload["access_token"]
    assert payload["user"]["email"] == "login-bootstrap@example.com"


def test_auth_signup_existing_user_returns_conflict(client: TestClient) -> None:
    first = client.post(
        "/auth/signup",
        json={
            "email": "duplicate@example.com",
            "password": "password123",
            "full_name": "First User",
        },
    )
    assert first.status_code == 201, first.text

    duplicate = client.post(
        "/auth/signup",
        json={
            "email": "duplicate@example.com",
            "password": "password123",
            "full_name": "Second User",
        },
    )
    assert duplicate.status_code == 409, duplicate.text
    payload = duplicate.json()
    assert payload["code"] == "AUTH_USER_ALREADY_EXISTS"
    assert payload["message"] == "User already exists"
    assert payload["statusCode"] == 409
    assert payload["requestId"]


def test_auth_logout_revokes_current_bearer_token(client: TestClient) -> None:
    token = _signup_and_token(client, "logout@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post("/auth/logout", headers=headers)

    assert response.status_code == 200, response.text
    assert response.json()["message"] == "Successfully logged out"
    assert token in client.app.state.fake_supabase.signed_out_tokens

    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 401, me.text


def test_auth_refresh_returns_frontend_compatible_session_payload(client: TestClient) -> None:
    signup = client.post(
        "/auth/signup",
        json={
            "email": "refresh@example.com",
            "password": "password123",
            "full_name": "Refresh User",
        },
    )
    assert signup.status_code == 201, signup.text
    refresh_token = signup.json()["refresh_token"]

    refreshed = client.post(
        "/auth/refresh",
        json={"refresh_token": refresh_token},
    )

    assert refreshed.status_code == 200, refreshed.text
    payload = refreshed.json()
    assert payload["access_token"]
    assert payload["refresh_token"]
    assert payload["session"]["access_token"] == payload["access_token"]
    assert payload["session"]["refresh_token"] == payload["refresh_token"]
    assert payload["session"]["expires_at"]
    assert payload["user"]["email"] == "refresh@example.com"


def test_authenticated_rate_limit_uses_bearer_identity_and_429_includes_request_id(
    client: TestClient,
) -> None:
    original_limits = dict(rate_limiter._limits)
    rate_limiter._buckets.clear()
    try:
        token_a = _signup_and_token(client, "ratelimit-a@example.com")
        token_b = _signup_and_token(client, "ratelimit-b@example.com")
        rate_limiter._limits["auth"] = (1 / 3600, 1)
        rate_limiter._buckets.clear()

        first = client.get("/auth/me", headers={"Authorization": f"Bearer {token_a}"})
        second = client.get("/auth/me", headers={"Authorization": f"Bearer {token_b}"})
        limited = client.get("/auth/me", headers={"Authorization": f"Bearer {token_a}"})
    finally:
        rate_limiter._limits = original_limits
        rate_limiter._buckets.clear()

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert limited.status_code == 429, limited.text
    assert limited.headers["X-Request-ID"]
    payload = limited.json()
    assert payload["code"] == "RATE_LIMIT_EXCEEDED"
    assert payload["requestId"] == limited.headers["X-Request-ID"]


def test_forgot_password_uses_supabase_and_frontend_reset_redirect(client: TestClient) -> None:
    _signup_and_token(client, "forgot@example.com")

    response = client.post(
        "/auth/forgot-password",
        json={"email": "forgot@example.com"},
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["message"] == "Password reset email sent if account exists"
    assert client.app.state.fake_supabase.password_reset_requests == [
        {
            "email": "forgot@example.com",
            "redirect_to": "http://localhost:5173/reset-password",
        }
    ]


def test_reset_password_updates_credentials_for_valid_token(client: TestClient) -> None:
    email = "recover@example.com"
    _signup_and_token(client, email)

    forgot = client.post("/auth/forgot-password", json={"email": email})
    assert forgot.status_code == 200, forgot.text

    fake_supabase = client.app.state.fake_supabase
    token = next(iter(fake_supabase.password_reset_tokens))

    reset = client.post(
        "/auth/reset-password",
        json={"token": token, "new_password": "NewPassword123!"},
    )
    assert reset.status_code == 200, reset.text

    old_login = client.post(
        "/auth/login",
        json={"email": email, "password": "password123"},
    )
    assert old_login.status_code == 401, old_login.text

    new_login = client.post(
        "/auth/login",
        json={"email": email, "password": "NewPassword123!"},
    )
    assert new_login.status_code == 200, new_login.text


def test_reset_password_rejects_invalid_token(client: TestClient) -> None:
    response = client.post(
        "/auth/reset-password",
        json={"token": "invalid-token", "new_password": "NewPassword123!"},
    )

    assert response.status_code == 400, response.text
    payload = response.json()
    assert payload["code"] == "AUTH_RESET_TOKEN_EXPIRED"
    assert payload["message"] == "Invalid or expired reset token"
    assert payload["statusCode"] == 400
    assert payload["requestId"]


def test_invalid_token_payload_returns_401(client: TestClient) -> None:
    client.app.state.fake_supabase.tokens["broken-token"] = {
        "id": "not-a-uuid",
        "email": "broken@example.com",
    }

    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer broken-token"},
    )

    assert response.status_code == 401, response.text
    payload = response.json()
    assert payload["code"] == "AUTH_INVALID_TOKEN"
    assert payload["message"] == "Invalid token payload"
    assert payload["statusCode"] == 401
    assert payload["requestId"]


def test_auth_login_invalid_credentials_returns_normalized_error(client: TestClient) -> None:
    _signup_and_token(client, "bad-password@example.com")

    response = client.post(
        "/auth/login",
        json={"email": "bad-password@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401, response.text
    payload = response.json()
    assert payload["code"] == "AUTH_INVALID_CREDENTIALS"
    assert payload["message"] == "Incorrect email or password"
    assert payload["statusCode"] == 401
    assert payload["requestId"]


def test_pipeline_continue_stage_returns_pipeline_payload(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _signup_and_token(client, "continue-stage@example.com")
    project_id = _create_project(client, token, "Continue Stage")
    headers = {"Authorization": f"Bearer {token}"}

    status = PipelineStatus(
        current_phase=Phase.ASSET_GENERATION,
        status="stage_complete",
        started_at=datetime.now(UTC).isoformat(),
    )

    class _OrchestratorStub:
        async def get_context(self, _project_id: UUID) -> dict[str, object]:
            return {}

    async def _noop_continue(_project_id: UUID) -> None:
        return None

    async def _fake_status(_project_id: UUID) -> PipelineStatus:
        return status

    monkeypatch.setattr(pipeline_routes, "continue_pipeline_stage", _noop_continue)
    monkeypatch.setattr(pipeline_routes, "get_pipeline_status", _fake_status)
    monkeypatch.setattr(pipeline_routes, "get_pipeline_orchestrator", lambda: _OrchestratorStub())

    response = client.post(f"/projects/{project_id}/pipeline/continue-stage", headers=headers)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["data"]["pipeline"]["project_id"] == project_id
    assert payload["data"]["pipeline"]["status"] == "stage_complete"


def test_pipeline_extend_scope_returns_pipeline_payload(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _signup_and_token(client, "extend-scope@example.com")
    project_id = _create_project(client, token, "Extend Scope")
    headers = {"Authorization": f"Bearer {token}"}

    status = PipelineStatus(
        current_phase=Phase.ASSET_GENERATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    )

    class _OrchestratorStub:
        async def get_context(self, _project_id: UUID) -> dict[str, object]:
            return {}

    async def _noop_extend(_project_id: UUID, _target_stage: str) -> None:
        return None

    async def _fake_status(_project_id: UUID) -> PipelineStatus:
        return status

    monkeypatch.setattr(pipeline_routes, "extend_pipeline_scope", _noop_extend)
    monkeypatch.setattr(pipeline_routes, "get_pipeline_status", _fake_status)
    monkeypatch.setattr(pipeline_routes, "get_pipeline_orchestrator", lambda: _OrchestratorStub())

    response = client.post(
        f"/projects/{project_id}/pipeline/extend-scope",
        headers=headers,
        json={"target_stage": "videos"},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["data"]["pipeline"]["project_id"] == project_id
    assert payload["data"]["pipeline"]["status"] == "running"
    assert payload["data"]["target_stage"] == "videos"


def test_http_exception_responses_include_normalized_error_contract(client: TestClient) -> None:
    response = client.get(
        "/projects/not-a-uuid",
        headers={"Authorization": "Bearer missing-token"},
    )

    assert response.status_code == 401, response.text
    payload = response.json()
    assert payload["code"] == "AUTH_INVALID_TOKEN"
    assert payload["message"] == "Invalid token"
    assert payload["statusCode"] == 401
    assert payload["requestId"]


def test_project_search_delegates_to_repository_pagination(client: TestClient) -> None:
    token = _signup_and_token(client, "search@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    project_names = ["Alpha Launch", "Beta Launch", "Alpha Retrospective"]
    for name in project_names:
        created = client.post("/projects", json={"name": name}, headers=headers)
        assert created.status_code == 201, created.text

    response = client.get(
        "/projects",
        params={"search": "alpha", "page": 2, "page_size": 1},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["total"] == 2
    assert [item["name"] for item in payload["items"]] == ["Alpha Retrospective"]
    assert "config" not in payload["items"][0]
    assert client.app.state.fake_projects.get_by_user_calls[-1]["search"] == "alpha"
    assert client.app.state.fake_projects.count_by_user_calls[-1]["search"] == "alpha"


def test_project_patch_updates_generation_config(client: TestClient) -> None:
    token = _signup_and_token(client, "project-update-config@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    project_id = _create_project(client, token, "Patchable Project")

    response = client.patch(
        f"/projects/{project_id}",
        json={
            "target_stage": "videos",
            "skip_audio": True,
            "qc_required": True,
            "require_approval": True,
        },
        headers=headers,
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["config"]["target_stage"] == "videos"
    assert payload["config"]["skip_audio"] is True
    assert payload["config"]["qc_required"] is True
    assert payload["config"]["require_approval"] is True
    assert client.app.state.fake_projects.rows[project_id]["user_preferences"] == {
        "aspect_ratio": "16:9",
        "target_resolution": "1080p",
        "frame_rate": 24,
        "target_stage": "videos",
        "skip_audio": True,
        "qc_required": True,
        "require_approval": True,
    }


def test_project_patch_preserves_untouched_generation_config_fields(client: TestClient) -> None:
    token = _signup_and_token(client, "project-patch-preserve@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/projects",
        json={
            "name": "Config Preserve Project",
            "aspect_ratio": "9:16",
            "resolution": "4k",
            "frame_rate": 30,
            "target_duration": 42,
            "target_stage": "images",
            "skip_audio": False,
            "qc_required": True,
            "require_approval": True,
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]

    response = client.patch(
        f"/projects/{project_id}",
        json={"target_stage": "videos"},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    payload = response.json()
    assert payload["config"] == {
        "aspect_ratio": "9:16",
        "target_resolution": "4k",
        "frame_rate": 30,
        "target_duration": 42,
        "target_stage": "videos",
        "skip_audio": False,
        "qc_required": True,
        "require_approval": True,
    }
    assert client.app.state.fake_projects.rows[project_id]["user_preferences"] == {
        "aspect_ratio": "9:16",
        "target_resolution": "4k",
        "frame_rate": 30,
        "target_duration": 42,
        "target_stage": "videos",
        "skip_audio": False,
        "qc_required": True,
        "require_approval": True,
    }


def test_project_patch_non_config_preserves_legacy_resolution_preferences(
    client: TestClient,
) -> None:
    token = _signup_and_token(client, "project-legacy-resolution@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    project_id = _create_project(client, token, "Legacy Config Project")

    legacy_preferences = {
        "aspect_ratio": "9:16",
        "resolution": "4k",
        "frame_rate": 30,
        "target_duration": 42,
        "target_stage": "videos",
        "skip_audio": True,
        "qc_required": True,
        "require_approval": True,
    }
    client.app.state.fake_projects.rows[project_id]["user_preferences"] = dict(legacy_preferences)

    response = client.patch(
        f"/projects/{project_id}",
        json={"description": "Updated description only"},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    payload = response.json()
    assert payload["description"] == "Updated description only"
    assert payload["config"] == {
        "aspect_ratio": "9:16",
        "target_resolution": "4k",
        "frame_rate": 30,
        "target_duration": 42,
        "target_stage": "videos",
        "skip_audio": True,
        "qc_required": True,
        "require_approval": True,
    }
    assert client.app.state.fake_projects.rows[project_id]["user_preferences"] == legacy_preferences


def test_duplicate_project_preserves_description_preferences_and_script(
    client: TestClient,
) -> None:
    token = _signup_and_token(client, "duplicate-project@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/projects",
        json={
            "name": "Original Project",
            "description": "Keep this description",
            "aspect_ratio": "9:16",
            "resolution": "4k",
            "frame_rate": 30,
            "target_duration": 42,
            "target_stage": "videos",
            "skip_audio": True,
            "qc_required": True,
            "require_approval": True,
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    source_project_id = created.json()["id"]
    client.app.state.fake_projects.rows[source_project_id]["master_script"] = {
        "metadata": {"title": "Original Script"},
    }

    duplicated = client.post(
        f"/projects/{source_project_id}/duplicate",
        headers=headers,
    )
    assert duplicated.status_code == 201, duplicated.text

    duplicate_id = duplicated.json()["id"]
    duplicate = client.app.state.fake_projects.rows[duplicate_id]
    duplicate_payload = duplicated.json()

    assert duplicate["description"] == "Keep this description"
    assert duplicate["master_script"] == {"metadata": {"title": "Original Script"}}
    assert duplicate["user_preferences"] == {
        "aspect_ratio": "9:16",
        "target_resolution": "4k",
        "frame_rate": 30,
        "target_stage": "videos",
        "skip_audio": True,
        "target_duration": 42,
        "qc_required": True,
        "require_approval": True,
    }
    assert duplicate_payload["config"] == {
        "aspect_ratio": "9:16",
        "target_resolution": "4k",
        "frame_rate": 30,
        "target_stage": "videos",
        "skip_audio": True,
        "target_duration": 42,
        "qc_required": True,
        "require_approval": True,
    }


def test_chat_stream_alias_accepts_message_payload(client: TestClient) -> None:
    token = _signup_and_token(client, "stream@example.com")
    project_id = _create_project(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        f"/chat/{project_id}/stream",
        json={"message": "hello stream"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert "text/event-stream" in response.headers["content-type"]
    assert "data: [DONE]" in response.text


def test_pipeline_endpoints_use_real_status_payload(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _signup_and_token(client, "pipeline@example.com")
    project_id = _create_project(client, token)
    headers = {"Authorization": f"Bearer {token}"}
    monkeypatch.setattr("app.pipeline.readiness.settings.VEO3_API_URL", "https://video.example")
    monkeypatch.setattr(
        "app.pipeline.readiness.settings.AUDIO_TTS_API_URL", "https://audio.example"
    )
    monkeypatch.setattr(
        "app.pipeline.readiness.settings.ASSEMBLY_API_URL", "https://assembly.example"
    )
    monkeypatch.setattr("app.pipeline.readiness.settings.ASSEMBLY_USE_LOCAL_FFMPEG", False)
    status = PipelineStatus(
        current_phase=Phase.IDEATION,
        status="running",
        started_at=datetime.now(UTC).isoformat(),
    )

    class _OrchestratorStub:
        async def get_context(self, _project_id: UUID) -> dict[str, object]:
            return {}

    async def _noop_start(*_args, **_kwargs) -> None:
        return None

    async def _fake_status(_project_id: UUID) -> PipelineStatus:
        return status

    monkeypatch.setattr(pipeline_routes, "start_pipeline_for_project", _noop_start)
    monkeypatch.setattr(pipeline_routes, "get_pipeline_status", _fake_status)
    monkeypatch.setattr(pipeline_routes, "get_pipeline_orchestrator", lambda: _OrchestratorStub())

    started = client.post(f"/projects/{project_id}/pipeline/start", headers=headers)
    assert started.status_code == 200, started.text

    status_response = client.get(f"/projects/{project_id}/pipeline", headers=headers)
    assert status_response.status_code == 200, status_response.text
    payload = status_response.json()
    assert payload["project_id"] == project_id
    assert "phases" in payload


def test_pipeline_readiness_endpoint_reports_missing_video_provider(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _signup_and_token(client, "pipeline-readiness@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/projects",
        json={
            "name": "Readiness Project",
            "target_stage": "assembly",
            "skip_audio": True,
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]

    monkeypatch.setattr("app.pipeline.readiness.settings.VEO3_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.VIDEO_PROVIDER_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.VIDEO_PROVIDER_FALLBACK_API_URL", None)
    monkeypatch.setattr(
        "app.pipeline.readiness.settings.ASSEMBLY_API_URL", "https://assembly.example"
    )
    monkeypatch.setattr("app.pipeline.readiness.settings.ASSEMBLY_USE_LOCAL_FFMPEG", False)

    response = client.get(
        f"/projects/{project_id}/pipeline/readiness",
        headers=headers,
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["ready"] is False
    assert payload["qc_required"] is False
    assert payload["require_approval"] is False
    assert payload["blockers"][0]["code"] == "missing_video_provider"
    assert payload["recommended_scope"] == {
        "target_stage": "images",
        "skip_audio": True,
        "qc_required": False,
        "require_approval": False,
    }


def test_pipeline_start_returns_conflict_when_media_readiness_is_blocked(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _signup_and_token(client, "pipeline-start-blocked@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/projects",
        json={
            "name": "Blocked Pipeline Project",
            "target_stage": "assembly",
            "skip_audio": True,
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]

    monkeypatch.setattr("app.pipeline.readiness.settings.VEO3_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.VIDEO_PROVIDER_API_URL", None)
    monkeypatch.setattr("app.pipeline.readiness.settings.VIDEO_PROVIDER_FALLBACK_API_URL", None)
    monkeypatch.setattr(
        "app.pipeline.readiness.settings.ASSEMBLY_API_URL", "https://assembly.example"
    )
    monkeypatch.setattr("app.pipeline.readiness.settings.ASSEMBLY_USE_LOCAL_FFMPEG", False)

    response = client.post(
        f"/projects/{project_id}/pipeline/start",
        headers=headers,
    )

    assert response.status_code == 409, response.text
    payload = response.json()
    assert payload["code"] == "PIPELINE_NOT_READY"
    assert payload["details"]["blockers"][0]["code"] == "missing_video_provider"


def test_websocket_requires_auth_and_project_ownership(client: TestClient) -> None:
    owner_token = _signup_and_token(client, "ws-owner@example.com")
    other_token = _signup_and_token(client, "ws-other@example.com")
    project_id = _create_project(client, owner_token, "WS Project")

    with client.websocket_connect(f"/ws/{project_id}") as socket:
        with pytest.raises(Exception):
            socket.receive_json()

    with client.websocket_connect(f"/ws/{project_id}?token={other_token}") as socket:
        with pytest.raises(Exception):
            socket.receive_json()

    with client.websocket_connect(f"/ws/{project_id}?token={owner_token}") as socket:
        payload = socket.receive_json()
        assert payload["type"] == "connection_ack"
        assert payload["project_id"] == project_id


def test_websocket_immediate_disconnect_can_reconnect(client: TestClient) -> None:
    token = _signup_and_token(client, "ws-reconnect@example.com")
    project_id = _create_project(client, token, "WS Reconnect")

    with client.websocket_connect(f"/ws/{project_id}?token={token}") as socket:
        socket.close()

    with client.websocket_connect(f"/ws/{project_id}?token={token}") as socket:
        payload = socket.receive_json()
        assert payload["type"] == "connection_ack"
        assert payload["project_id"] == project_id


def test_regenerate_asset_invalid_type_returns_validation_error(client: TestClient) -> None:
    token = _signup_and_token(client, "generation-invalid@example.com")
    project_id = _create_project(client, token, "Generation Invalid")
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        f"/generation/regenerate-asset/{project_id}",
        params={"asset_type": "invalid_type"},
        headers=headers,
        json={"name": "bad"},
    )

    assert response.status_code == 400, response.text


def test_project_asset_upload_rejects_unsupported_content_type(
    client: TestClient,
) -> None:
    token = _signup_and_token(client, "upload-type@example.com")
    project_id = _create_project(client, token, "Upload Type")
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        f"/projects/{project_id}/assets/upload",
        headers=headers,
        data={"type": "image"},
        files={"file": ("payload.exe", b"boom", "application/x-msdownload")},
    )

    assert response.status_code == 400, response.text
    body = response.json()
    error_msg = body.get("detail") or body.get("message") or ""
    assert "Unsupported file content type" in error_msg


def test_asset_magic_bytes_validation_rejects_mismatched_content_type(tmp_path) -> None:
    target = tmp_path / "payload.png"
    target.write_bytes(b"MZ\x90\x00pretend-executable")

    with pytest.raises(HTTPException) as exc_info:
        asset_routes._validate_file_magic_bytes(target, "image/png")

    assert exc_info.value.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE


def test_project_asset_upload_rejects_files_over_limit(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _signup_and_token(client, "upload-size@example.com")
    project_id = _create_project(client, token, "Upload Size")
    headers = {"Authorization": f"Bearer {token}"}
    monkeypatch.setattr(asset_routes, "MAX_UPLOAD_BYTES", 8)

    response = client.post(
        f"/projects/{project_id}/assets/upload",
        headers=headers,
        data={"type": "image"},
        files={"file": ("frame.png", PNG_BYTES + b"0123456789", "image/png")},
    )

    assert response.status_code == 413, response.text
    body = response.json()
    error_msg = body.get("detail") or body.get("message") or ""
    assert "exceeds" in error_msg.lower() or "limit" in error_msg.lower()


def test_checkpoint_regenerate_rejects_cross_project_asset_ids(client: TestClient) -> None:
    token = _signup_and_token(client, "cross-project-regen@example.com")
    project_a = _create_project(client, token, "Project A")
    project_b = _create_project(client, token, "Project B")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        f"/projects/{project_b}/assets/upload",
        headers=headers,
        data={"type": "style_frame"},
        files={"file": ("seed.png", PNG_BYTES, "image/png")},
    )
    assert created.status_code == 200, created.text
    foreign_asset_id = created.json()["asset"]["id"]

    regenerate = client.post(
        f"/projects/{project_a}/pipeline/assets/regenerate",
        headers=headers,
        json={"asset_ids": [foreign_asset_id], "feedback": "retry"},
    )
    assert regenerate.status_code == 404, regenerate.text
    body = regenerate.json()
    error_msg = body.get("detail") or body.get("message") or ""
    assert "not found" in error_msg.lower() or "no matching" in error_msg.lower()


def test_asset_details_endpoint_enforces_project_scope(client: TestClient) -> None:
    token = _signup_and_token(client, "asset-details-scope@example.com")
    project_a = _create_project(client, token, "Scope A")
    project_b = _create_project(client, token, "Scope B")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        f"/projects/{project_b}/assets/upload",
        headers=headers,
        data={"type": "style_frame"},
        files={"file": ("seed.png", PNG_BYTES, "image/png")},
    )
    assert created.status_code == 200, created.text
    foreign_asset_id = created.json()["asset"]["id"]

    response = client.get(
        f"/projects/{project_a}/assets/{foreign_asset_id}/details",
        headers=headers,
    )
    assert response.status_code == 404, response.text
    body = response.json()
    error_msg = body.get("detail") or body.get("message") or ""
    assert "not found" in error_msg.lower()
