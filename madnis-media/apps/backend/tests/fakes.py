"""Shared fake repository implementations for tests."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import HTTPException, status


class FakeSupabase:
    def __init__(self) -> None:
        self.users: dict[str, dict] = {}
        self.tokens: dict[str, dict] = {}
        self.refresh_tokens: dict[str, dict] = {}
        self.password_reset_requests: list[dict[str, str | None]] = []
        self.password_reset_tokens: dict[str, str] = {}
        self.signed_out_tokens: list[str] = []

    def _issue_session(self, user: dict) -> dict:
        access = f"access-{uuid4()}"
        refresh = f"refresh-{uuid4()}"
        expires_at = int(time.time()) + 3600
        user_payload = {"id": user["id"], "email": user["email"], "user_metadata": {}}
        self.tokens[access] = user_payload
        self.refresh_tokens[refresh] = user_payload
        return {
            "access_token": access,
            "refresh_token": refresh,
            "expires_in": 3600,
            "expires_at": expires_at,
            "user": user_payload,
        }

    async def sign_up(self, email: str, password: str) -> dict:
        if email in self.users:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User already exists",
            )
        user = {"id": str(uuid4()), "email": email, "password": password, "user_metadata": {}}
        self.users[email] = user
        session = self._issue_session(user)
        return {
            "user": user,
            "session_created": True,
            **session,
        }

    async def sign_in(self, email: str, password: str) -> dict:
        user = self.users.get(email)
        if user is None or user["password"] != password:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
        return self._issue_session(user)

    async def refresh_token(self, refresh_token: str) -> dict:
        user = self.refresh_tokens.get(refresh_token)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            )
        return self._issue_session(user)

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
        master_script: dict | None = None,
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
            "master_script": master_script or {},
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
        master_script: dict | None = None,
        user_preferences: dict | None = None,
    ) -> dict:
        row = self.rows[str(project_id)]
        if name is not None:
            row["name"] = name
            row["title"] = name
        if description is not None:
            row["description"] = description
        if status_value is not None:
            row["status"] = status_value
        if master_script is not None:
            row["master_script"] = master_script
        if user_preferences is not None:
            row["user_preferences"] = user_preferences
        row["updated_at"] = datetime.now(UTC)
        return row

    async def update(self, project_id: UUID, data: dict) -> dict:
        row = self.rows[str(project_id)]
        row.update(data)
        row["updated_at"] = datetime.now(UTC)
        return row

    async def delete(self, project_id: UUID) -> bool:
        return self.rows.pop(str(project_id), None) is not None

    async def save_idea_document(self, project_id: UUID, payload: dict) -> None:
        _ = project_id, payload

    async def save_creative_brief(self, project_id: UUID, payload: dict) -> None:
        _ = project_id, payload

    async def save_master_script(self, project_id: UUID, payload: dict) -> None:
        _ = project_id, payload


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

    async def update(self, export_id: UUID, data: dict) -> dict:
        row = self.rows[str(export_id)]
        row.update(data)
        from datetime import UTC, datetime

        row["updated_at"] = datetime.now(UTC)
        return row

    async def get_by_id(self, export_id: UUID) -> dict | None:
        return self.rows.get(str(export_id))


class FakeActivityRepository:
    async def get_recent(self, project_id: UUID, limit: int = 20) -> list[dict]:
        _ = (project_id, limit)
        return []


class FakeRegistry:
    """Container for all fake repositories. Supports resetting state between tests."""

    def __init__(self) -> None:
        self.supabase = FakeSupabase()
        self.users = FakeUserRepository()
        self.projects = FakeProjectRepository()
        self.chat = FakeChatRepository()
        self.assets = FakeAssetRepository()
        self.shots = FakeShotRepository()
        self.exports = FakeExportRepository()
        self.activity = FakeActivityRepository()

    def reset(self) -> None:
        """Clear all mutable state so the next test starts fresh."""
        self.supabase.users.clear()
        self.supabase.tokens.clear()
        self.supabase.refresh_tokens.clear()
        self.supabase.password_reset_requests.clear()
        self.supabase.password_reset_tokens.clear()
        self.supabase.signed_out_tokens.clear()
        self.users.rows.clear()
        self.projects.rows.clear()
        self.projects.get_by_user_calls.clear()
        self.projects.count_by_user_calls.clear()
        self.chat.rows.clear()
        self.assets.rows.clear()
        self.shots.rows.clear()
        self.exports.rows.clear()
