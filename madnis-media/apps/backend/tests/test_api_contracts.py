from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from app.api.routes import access, ws
from app.db import (
    get_activity_log_repository,
    get_asset_repository,
    get_chat_repository,
    get_export_repository,
    get_project_repository,
    get_shot_repository,
    get_supabase,
    get_user_repository,
)
from app.main import app


class FakeSupabase:
    def __init__(self) -> None:
        self.users: dict[str, dict] = {}
        self.tokens: dict[str, dict] = {}

    async def sign_up(self, email: str, password: str) -> dict:
        if email in self.users:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User already exists",
            )
        user = {"id": str(uuid4()), "email": email, "password": password, "user_metadata": {}}
        self.users[email] = user
        return {"user": user, "session_created": True}

    async def sign_in(self, email: str, password: str) -> dict:
        user = self.users.get(email)
        if user is None or user["password"] != password:
            raise Exception("invalid credentials")
        access = f"access-{uuid4()}"
        refresh = f"refresh-{uuid4()}"
        self.tokens[access] = {"id": user["id"], "email": user["email"]}
        return {
            "access_token": access,
            "refresh_token": refresh,
            "user": {"id": user["id"], "email": user["email"], "user_metadata": {}},
        }

    async def refresh_token(self, refresh_token: str) -> dict:
        _ = refresh_token
        access = f"access-{uuid4()}"
        self.tokens[access] = {"id": str(uuid4()), "email": "refreshed@example.com"}
        return {"access_token": access, "refresh_token": f"refresh-{uuid4()}"}

    async def get_user(self, token: str) -> dict:
        user = self.tokens.get(token)
        if user is None:
            raise Exception("invalid token")
        return user


class FakeUserRepository:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    async def get_profile(
        self,
        user_id: UUID,
        use_admin: bool = False,
        user_token: str | None = None,
    ) -> dict | None:
        _ = use_admin
        _ = user_token
        return self.rows.get(str(user_id))

    async def upsert_profile(
        self,
        user_id: UUID,
        data: dict,
        use_admin: bool = False,
        user_token: str | None = None,
    ) -> dict:
        _ = use_admin
        _ = user_token
        now = datetime.now(UTC)
        existing = self.rows.get(str(user_id), {})
        row = {
            "id": str(user_id),
            "email": data.get("email", existing.get("email", "")),
            "full_name": data.get("full_name", existing.get("full_name")),
            "avatar_url": data.get("avatar_url", existing.get("avatar_url")),
            "preferences": data.get("preferences", existing.get("preferences", {})),
            "created_at": existing.get("created_at", now),
            "updated_at": now,
        }
        self.rows[str(user_id)] = row
        return row

    async def update_profile(self, user_id: UUID, data: dict) -> dict:
        current = self.rows[str(user_id)]
        current.update(data)
        current["updated_at"] = datetime.now(UTC)
        return current


class FakeProjectRepository:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    async def create_project(self, user_id: UUID, name: str, metadata: dict | None = None) -> dict:
        now = datetime.now(UTC)
        project_id = str(uuid4())
        row = {
            "id": project_id,
            "owner_id": str(user_id),
            "user_id": str(user_id),
            "name": name,
            "title": name,
            "status": "draft",
            "master_script": metadata or {},
            "pipeline_status": {},
            "created_at": now,
            "updated_at": now,
        }
        self.rows[project_id] = row
        return row

    async def get_by_user(
        self,
        user_id: UUID,
        status_filter: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        rows = [r for r in self.rows.values() if r["owner_id"] == str(user_id)]
        if status_filter:
            rows = [r for r in rows if r["status"] == status_filter]
        return rows[offset : offset + limit]

    async def get_by_id(self, project_id: UUID) -> dict | None:
        return self.rows.get(str(project_id))

    async def get(self, project_id: UUID) -> dict | None:
        return await self.get_by_id(project_id)

    async def update_project(
        self,
        project_id: UUID,
        name: str | None = None,
        status_value: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        row = self.rows[str(project_id)]
        if name is not None:
            row["name"] = name
            row["title"] = name
        if status_value is not None:
            row["status"] = status_value
        if metadata is not None:
            row["master_script"] = metadata
        row["updated_at"] = datetime.now(UTC)
        return row

    async def update(self, project_id: UUID, data: dict) -> dict:
        row = self.rows[str(project_id)]
        row.update(data)
        row["updated_at"] = datetime.now(UTC)
        return row

    async def save_idea_document(self, project_id: UUID, idea_doc: dict) -> dict:
        return await self.update(project_id, {"idea_document": idea_doc})

    async def save_creative_brief(self, project_id: UUID, brief: dict) -> dict:
        return await self.update(project_id, {"creative_brief": brief})

    async def save_master_script(self, project_id: UUID, script: dict) -> dict:
        return await self.update(project_id, {"master_script": script})

    async def delete(self, project_id: UUID) -> bool:
        return self.rows.pop(str(project_id), None) is not None


class FakeChatRepository:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    async def get_messages(self, project_id: UUID, limit: int = 50, offset: int = 0) -> list[dict]:
        rows = [m for m in self.rows if m["project_id"] == str(project_id)]
        return rows[offset : offset + limit]

    async def add_message(
        self, project_id: UUID, role: str, content: str, metadata: dict | None = None
    ) -> dict:
        row = {
            "id": str(uuid4()),
            "project_id": str(project_id),
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "created_at": datetime.now(UTC),
        }
        self.rows.append(row)
        return row

    async def clear_messages(self, project_id: UUID) -> None:
        self.rows = [m for m in self.rows if m["project_id"] != str(project_id)]

    async def get_conversation_context(self, project_id: UUID, limit: int = 10) -> list[dict]:
        rows = [m for m in self.rows if m["project_id"] == str(project_id)]
        return rows[-limit:]


class FakeAssetRepository:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    async def get_by_project(self, project_id: UUID, asset_type: str | None = None) -> list[dict]:
        rows = [a for a in self.rows.values() if a["project_id"] == str(project_id)]
        if asset_type:
            rows = [a for a in rows if a["asset_type"] == asset_type]
        return rows

    async def get_by_id(self, asset_id: UUID) -> dict | None:
        return self.rows.get(str(asset_id))

    async def create_asset(
        self,
        project_id: UUID,
        asset_type: str,
        file_url: str | None = None,
        metadata: dict | None = None,
        **kwargs: dict,
    ) -> dict:
        now = datetime.now(UTC)
        asset_id = str(uuid4())
        row = {
            "id": asset_id,
            "project_id": str(project_id),
            "asset_type": asset_type,
            "status": kwargs.get("status", "pending"),
            "file_url": file_url,
            "thumbnail_url": None,
            "metadata": metadata or {},
            "shot_id": None,
            "character_id": None,
            "location_id": None,
            "created_at": now,
            "updated_at": now,
        }
        self.rows[asset_id] = row
        return row

    async def update_asset(self, asset_id: UUID, data: dict) -> dict:
        row = self.rows[str(asset_id)]
        row.update(data)
        row["updated_at"] = datetime.now(UTC)
        return row

    async def approve(self, asset_id: UUID) -> dict:
        return await self.update_asset(asset_id, {"status": "approved"})


class FakeShotRepository:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    async def get_by_project(self, project_id: UUID) -> list[dict]:
        return [s for s in self.rows.values() if s["project_id"] == str(project_id)]

    async def get_by_shot_ref(self, shot_ref: str) -> dict | None:
        return self.rows.get(shot_ref)

    async def update_shot(self, shot_ref: str, data: dict) -> dict:
        row = self.rows[shot_ref]
        row.update(data)
        return row


class FakeExportRepository:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    async def create_export(self, project_id: UUID, format: str, resolution: str) -> dict:
        now = datetime.now(UTC)
        export_id = str(uuid4())
        row = {
            "id": export_id,
            "project_id": str(project_id),
            "status": "pending",
            "progress": 0.0,
            "format": format,
            "resolution": resolution,
            "output_url": None,
            "error_message": None,
            "created_at": now,
            "updated_at": now,
        }
        self.rows[export_id] = row
        return row

    async def get_by_id(self, export_id: UUID) -> dict | None:
        return self.rows.get(str(export_id))


class FakeActivityRepository:
    async def get_recent(self, project_id: UUID, limit: int = 20) -> list[dict]:
        _ = (project_id, limit)
        return []


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    fake_supabase = FakeSupabase()
    fake_users = FakeUserRepository()
    fake_projects = FakeProjectRepository()
    fake_chat = FakeChatRepository()
    fake_assets = FakeAssetRepository()
    fake_shots = FakeShotRepository()
    fake_exports = FakeExportRepository()
    fake_activity = FakeActivityRepository()

    app.dependency_overrides[get_supabase] = lambda: fake_supabase
    app.dependency_overrides[get_user_repository] = lambda: fake_users
    app.dependency_overrides[get_project_repository] = lambda: fake_projects
    app.dependency_overrides[get_chat_repository] = lambda: fake_chat
    app.dependency_overrides[get_asset_repository] = lambda: fake_assets
    app.dependency_overrides[get_shot_repository] = lambda: fake_shots
    app.dependency_overrides[get_export_repository] = lambda: fake_exports
    app.dependency_overrides[get_activity_log_repository] = lambda: fake_activity

    monkeypatch.setattr(ws, "get_supabase", lambda: fake_supabase)
    monkeypatch.setattr(access, "get_project_repository", lambda: fake_projects)

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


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
    assert duplicate.json()["detail"] == "User already exists"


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


def test_pipeline_endpoints_use_real_status_payload(client: TestClient) -> None:
    token = _signup_and_token(client, "pipeline@example.com")
    project_id = _create_project(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    started = client.post(f"/projects/{project_id}/pipeline/start", headers=headers)
    assert started.status_code == 200, started.text

    status_response = client.get(f"/projects/{project_id}/pipeline", headers=headers)
    assert status_response.status_code == 200, status_response.text
    payload = status_response.json()
    assert payload["project_id"] == project_id
    assert "phases" in payload


def test_project_detail_includes_saved_brief_and_idea_document(client: TestClient) -> None:
    token = _signup_and_token(client, "brief-detail@example.com")
    project_id = _create_project(client, token, "Character Review")
    headers = {"Authorization": f"Bearer {token}"}

    repo = app.dependency_overrides[get_project_repository]()
    repo.rows[project_id]["creative_brief"] = {
        "title": "Character Review",
        "logline": "A courier outruns a collapsing city.",
        "main_characters": [
            {
                "character_id": "maya",
                "name": "Maya",
                "role": "protagonist",
                "description": "A determined bike courier with impossible timing.",
            }
        ],
        "setting": "A vertical megacity at dusk",
        "three_act_structure": "Act 1 setup, Act 2 chase, Act 3 escape",
        "visual_tone": "Neon kinetic thriller",
        "target_duration": 60,
        "technical_specs": {"aspect_ratio": "16:9", "resolution": "1080p"},
    }
    repo.rows[project_id]["idea_document"] = {
        "raw_idea": "A courier outruns a collapsing city.",
        "clarifications": [],
        "creative_summary": "A neon chase through a collapsing skyline.",
        "dimension_scores": {
            "plot": 0.8,
            "characters": 0.9,
            "world": 0.7,
            "tone": 0.8,
            "audience": 0.7,
            "duration": 0.8,
            "technical": 0.7,
        },
        "total_confidence": 0.8,
    }

    response = client.get(f"/projects/{project_id}", headers=headers)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["creative_brief"]["main_characters"][0]["name"] == "Maya"
    assert payload["idea_document"]["raw_idea"] == "A courier outruns a collapsing city."


def test_pipeline_status_includes_checkpoint_context_payload(client: TestClient) -> None:
    token = _signup_and_token(client, "checkpoint-payload@example.com")
    project_id = _create_project(client, token, "Checkpoint Payload")
    headers = {"Authorization": f"Bearer {token}"}

    repo = app.dependency_overrides[get_project_repository]()
    repo.rows[project_id]["pipeline_status"] = {
        "current_phase": "ideation",
        "phase_progress": 1.0,
        "overall_progress": 0.25,
        "status": "checkpoint",
        "error": None,
        "checkpoint_data": {
            "phase": "ideation",
            "context": {
                "creative_brief": {
                    "title": "Checkpoint Payload",
                    "logline": "A rookie pilot navigates a storm front.",
                    "main_characters": [
                        {
                            "character_id": "nova",
                            "name": "Nova",
                            "role": "protagonist",
                            "description": "A fearless rookie pilot.",
                        }
                    ],
                    "setting": "Storm belt above the ocean",
                    "three_act_structure": "Launch, crisis, recovery",
                    "visual_tone": "Aerial spectacle",
                    "target_duration": 45,
                    "technical_specs": {"aspect_ratio": "16:9"},
                }
            },
            "result_data": {},
            "error": None,
        },
        "retry_count": 0,
        "retry_history": [],
        "phase_timestamps": {},
        "last_cost_estimate": 0.0,
        "last_time_estimate_seconds": 0,
        "started_at": datetime.now(UTC).isoformat(),
        "completed_at": None,
    }

    response = client.get(f"/projects/{project_id}/pipeline/status", headers=headers)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["checkpoint_required"] == "ideation"
    assert payload["checkpoint_data"]["context"]["creative_brief"]["main_characters"][0]["name"] == "Nova"


def test_websocket_requires_auth_and_project_ownership(client: TestClient) -> None:
    owner_token = _signup_and_token(client, "ws-owner@example.com")
    other_token = _signup_and_token(client, "ws-other@example.com")
    project_id = _create_project(client, owner_token, "WS Project")

    with pytest.raises(Exception):
        with client.websocket_connect(f"/ws/{project_id}"):
            pass

    with pytest.raises(Exception):
        with client.websocket_connect(f"/ws/{project_id}?token={other_token}"):
            pass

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
