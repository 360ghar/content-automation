from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from app.api.routes import access, ws
from app.api.routes import assets as asset_routes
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
        self.password_reset_requests: list[dict[str, str | None]] = []
        self.password_reset_tokens: dict[str, str] = {}
        self.signed_out_tokens: list[str] = []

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
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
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
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            )
        return user

    async def sign_out(self, token: str) -> None:
        self.signed_out_tokens.append(token)
        self.tokens.pop(token, None)

    async def send_password_reset_email(
        self,
        email: str,
        redirect_to: str | None = None,
    ) -> dict[str, str]:
        self.password_reset_requests.append(
            {
                "email": email,
                "redirect_to": redirect_to,
            }
        )
        if email in self.users:
            token = f"reset-{uuid4()}"
            self.password_reset_tokens[token] = email
        return {"message": "Password reset email sent if account exists"}

    async def reset_password(self, token: str, new_password: str) -> None:
        email = self.password_reset_tokens.pop(token, None)
        if email is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired reset token",
            )
        self.users[email]["password"] = new_password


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
        self.get_by_user_calls: list[dict[str, str | int | None]] = []
        self.count_by_user_calls: list[dict[str, str | None]] = []

    async def create_project(
        self,
        user_id: UUID,
        name: str,
        description: str | None = None,
        metadata: dict | None = None,
        user_preferences: dict | None = None,
    ) -> dict:
        now = datetime.now(UTC)
        project_id = str(uuid4())
        row = {
            "id": project_id,
            "owner_id": str(user_id),
            "user_id": str(user_id),
            "name": name,
            "description": description,
            "title": name,
            "status": "draft",
            "master_script": metadata or {},
            "pipeline_status": {},
            "user_preferences": user_preferences or {},
            "created_at": now,
            "updated_at": now,
        }
        self.rows[project_id] = row
        return row

    async def get_by_user(
        self,
        user_id: UUID,
        status_filter: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        self.get_by_user_calls.append(
            {
                "user_id": str(user_id),
                "status_filter": status_filter,
                "search": search,
                "limit": limit,
                "offset": offset,
            }
        )
        rows = [r for r in self.rows.values() if r["owner_id"] == str(user_id)]
        if status_filter:
            rows = [r for r in rows if r["status"] == status_filter]
        if search:
            lowered = search.lower()
            rows = [r for r in rows if lowered in r["name"].lower()]
        return rows[offset : offset + limit]

    async def count_by_user(
        self,
        user_id: UUID,
        status_filter: str | None = None,
        search: str | None = None,
    ) -> int:
        self.count_by_user_calls.append(
            {
                "user_id": str(user_id),
                "status_filter": status_filter,
                "search": search,
            }
        )
        rows = [r for r in self.rows.values() if r["owner_id"] == str(user_id)]
        if status_filter:
            rows = [r for r in rows if r["status"] == status_filter]
        if search:
            lowered = search.lower()
            rows = [r for r in rows if lowered in r["name"].lower()]
        return len(rows)

    async def get_by_id(self, project_id: UUID) -> dict | None:
        return self.rows.get(str(project_id))

    async def get(self, project_id: UUID) -> dict | None:
        return await self.get_by_id(project_id)

    async def update_project(
        self,
        project_id: UUID,
        name: str | None = None,
        description: str | None = None,
        status_value: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        row = self.rows[str(project_id)]
        if name is not None:
            row["name"] = name
            row["title"] = name
        if description is not None:
            row["description"] = description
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

    async def delete(self, project_id: UUID) -> bool:
        return self.rows.pop(str(project_id), None) is not None


class FakeChatRepository:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    async def get_messages(self, project_id: UUID, limit: int = 50, offset: int = 0) -> list[dict]:
        rows = [m for m in self.rows if m["project_id"] == str(project_id)]
        return rows[offset : offset + limit]

    async def count_by_project(self, project_id: UUID) -> int:
        return len([m for m in self.rows if m["project_id"] == str(project_id)])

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
    app.state.fake_supabase = fake_supabase
    app.state.fake_projects = fake_projects

    monkeypatch.setattr(ws, "get_supabase", lambda: fake_supabase)
    monkeypatch.setattr(access, "get_project_repository", lambda: fake_projects)

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    del app.state.fake_supabase
    del app.state.fake_projects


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
    assert client.app.state.fake_projects.get_by_user_calls[-1]["search"] == "alpha"
    assert client.app.state.fake_projects.count_by_user_calls[-1]["search"] == "alpha"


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
        files={"file": ("frame.png", b"0123456789", "image/png")},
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
        files={"file": ("seed.png", b"seed-bytes", "image/png")},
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
        files={"file": ("seed.png", b"seed-bytes", "image/png")},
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
