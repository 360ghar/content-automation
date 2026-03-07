from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar
from uuid import UUID, uuid4

from fastapi import HTTPException, status

from app.db.supabase import SupabaseClient, get_supabase
from app.utils.logger import should_emit_repository_log

ModelType = TypeVar("ModelType")
logger = logging.getLogger(__name__)


class BaseRepository(ABC, Generic[ModelType]):
    def __init__(self, supabase: SupabaseClient, table_name: str):
        self._supabase = supabase
        self._table_name = table_name

    @property
    def client(self):
        return self._supabase.client

    @property
    def admin_client(self):
        return self._supabase.admin_client

    def _table(self, use_admin: bool = True):
        """Get table client. Defaults to admin client to bypass RLS for backend operations.

        Security: The backend enforces authorization at the API route level via
        ensure_project_access() and similar functions. RLS is bypassed for efficiency.
        """
        client = self.admin_client if use_admin else self.client
        return client.table(self._table_name)

    def _log_debug(self, message: str, **extra: Any) -> None:
        if should_emit_repository_log(logging.DEBUG):
            logger.debug(message, extra={"table": self._table_name, **extra})

    def _log_info(self, message: str, **extra: Any) -> None:
        if should_emit_repository_log(logging.INFO):
            logger.info(message, extra={"table": self._table_name, **extra})

    def _log_exception(self, operation: str, error: Exception, **extra: Any) -> None:
        logger.exception(
            "Repository operation failed",
            extra={"table": self._table_name, "operation": operation, "error": str(error), **extra},
        )

    async def get_by_id(self, id: UUID) -> ModelType | None:
        self._log_debug("Fetching record by id", record_id=str(id))
        try:
            response = self._table().select("*").eq("id", str(id)).execute()
            if response.data:
                self._log_debug("Record found", record_id=str(id))
                return self._parse_record(response.data[0])
            self._log_debug("Record not found", record_id=str(id))
            return None
        except Exception as e:
            self._log_exception("get_by_id", e, record_id=str(id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get(self, id: UUID) -> ModelType | None:
        return await self.get_by_id(id)

    async def get_all(
        self, limit: int = 100, offset: int = 0, order_by: str = "created_at"
    ) -> list[ModelType]:
        self._log_debug("Fetching all records", limit=limit, offset=offset, order_by=order_by)
        try:
            response = (
                self._table()
                .select("*")
                .order(order_by, desc=True)
                .range(offset, offset + limit - 1)
                .execute()
            )
            parsed = [self._parse_record(row) for row in response.data]
            self._log_debug("Fetched records", count=len(parsed), limit=limit, offset=offset)
            return parsed
        except Exception as e:
            self._log_exception("get_all", e, limit=limit, offset=offset, order_by=order_by)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def create(self, data: dict[str, Any]) -> ModelType:
        self._log_info("Creating record", keys=sorted(data.keys()))
        try:
            response = self._table().insert(data).execute()
            if response.data:
                self._log_info("Record created", record_id=str(response.data[0].get("id")))
                return self._parse_record(response.data[0])
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create record",
            )
        except Exception as e:
            self._log_exception("create", e, keys=sorted(data.keys()))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def update(self, id: UUID, data: dict[str, Any]) -> ModelType:
        self._log_info("Updating record", record_id=str(id), keys=sorted(data.keys()))
        try:
            response = self._table().update(data).eq("id", str(id)).execute()
            if response.data:
                self._log_info("Record updated", record_id=str(id))
                return self._parse_record(response.data[0])
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Record with id {id} not found",
            )
        except HTTPException:
            raise
        except Exception as e:
            self._log_exception("update", e, record_id=str(id), keys=sorted(data.keys()))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def delete(self, id: UUID) -> bool:
        self._log_info("Deleting record", record_id=str(id))
        try:
            response = self._table().delete().eq("id", str(id)).execute()
            deleted = len(response.data) > 0
            self._log_info("Delete operation completed", record_id=str(id), deleted=deleted)
            return deleted
        except Exception as e:
            self._log_exception("delete", e, record_id=str(id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def count(self, filters: dict[str, Any] | None = None) -> int:
        self._log_debug("Counting records", filter_keys=sorted((filters or {}).keys()))
        try:
            query = self._table().select("id", count="exact")
            if filters:
                for key, value in filters.items():
                    query = query.eq(key, value)
            response = query.execute()
            count = response.count or 0
            self._log_debug("Counted records", count=count)
            return count
        except Exception as e:
            self._log_exception("count", e, filter_keys=sorted((filters or {}).keys()))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    @abstractmethod
    def _parse_record(self, record: dict[str, Any]) -> ModelType:
        pass


class UserRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "users")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    def _table_for_context(self, use_admin: bool = False, user_token: str | None = None):
        if use_admin:
            return self._table(use_admin=True)
        if user_token:
            scoped_client = self._supabase.create_user_scoped_client(user_token)
            return scoped_client.table(self._table_name)
        return self._table()

    async def get_by_email(
        self,
        email: str,
        use_admin: bool = False,
        user_token: str | None = None,
    ) -> dict[str, Any] | None:
        self._log_debug("Fetching user by email", email=email, use_admin=use_admin)
        try:
            response = (
                self._table_for_context(use_admin=use_admin, user_token=user_token)
                .select("*")
                .eq("email", email)
                .execute()
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_by_email", e, email=email, use_admin=use_admin)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_profile(
        self,
        user_id: UUID,
        use_admin: bool = False,
        user_token: str | None = None,
    ) -> dict[str, Any] | None:
        self._log_debug("Fetching user profile", user_id=str(user_id), use_admin=use_admin)
        try:
            response = (
                self._table_for_context(use_admin=use_admin, user_token=user_token)
                .select("*")
                .eq("id", str(user_id))
                .execute()
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_profile", e, user_id=str(user_id), use_admin=use_admin)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def update_profile(self, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info("Updating user profile", user_id=str(user_id), keys=sorted(data.keys()))
        data["updated_at"] = datetime.now(UTC).isoformat()
        return await self.update(user_id, data)

    async def upsert_profile(
        self,
        user_id: UUID,
        data: dict[str, Any],
        use_admin: bool = False,
        user_token: str | None = None,
    ) -> dict[str, Any]:
        self._log_info("Upserting user profile", user_id=str(user_id), use_admin=use_admin)
        try:
            data["id"] = str(user_id)
            data["updated_at"] = datetime.now(UTC).isoformat()
            response = (
                self._table_for_context(
                    use_admin=use_admin,
                    user_token=user_token,
                )
                .upsert(data)
                .execute()
            )
            if response.data:
                return response.data[0]
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to upsert profile",
            )
        except Exception as e:
            self._log_exception("upsert_profile", e, user_id=str(user_id), use_admin=use_admin)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class ProjectRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "projects")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        parsed = record.copy()
        parsed["owner_id"] = record.get("owner_id") or record.get("user_id")
        parsed["name"] = record.get("name") or record.get("title")
        return parsed

    async def get_by_user(
        self,
        user_id: UUID,
        status_filter: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        self._log_debug(
            "Fetching projects by user",
            user_id=str(user_id),
            status_filter=status_filter,
            search=search,
            limit=limit,
            offset=offset,
        )
        try:
            query = (
                self._table()
                .select("*")
                .or_(f"user_id.eq.{user_id},owner_id.eq.{user_id}")
                .order("updated_at", desc=True)
                .range(offset, offset + limit - 1)
            )
            if status_filter:
                query = query.eq("status", status_filter)
            if search:
                query = query.ilike("name", f"%{search}%")
            response = query.execute()
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "get_by_user",
                e,
                user_id=str(user_id),
                status_filter=status_filter,
                search=search,
                limit=limit,
                offset=offset,
            )
            raise HTTPException(
                status_code=500,
                detail=f"Database error: {str(e)}",
            )

    async def count_by_user(
        self,
        user_id: UUID,
        status_filter: str | None = None,
        search: str | None = None,
    ) -> int:
        self._log_debug(
            "Counting projects by user",
            user_id=str(user_id),
            status_filter=status_filter,
            search=search,
        )
        try:
            query = (
                self._table()
                .select("id", count="exact")
                .or_(f"user_id.eq.{user_id},owner_id.eq.{user_id}")
            )
            if status_filter:
                query = query.eq("status", status_filter)
            if search:
                query = query.ilike("name", f"%{search}%")
            response = query.execute()
            return response.count or 0
        except Exception as e:
            self._log_exception(
                "count_by_user",
                e,
                user_id=str(user_id),
                status_filter=status_filter,
                search=search,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def create_project(
        self,
        user_id: UUID,
        name: str,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
        user_preferences: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._log_info("Creating project", user_id=str(user_id), project_name=name)
        payload: dict[str, Any] = {
            "user_id": str(user_id),
            "owner_id": str(user_id),
            "title": name,
            "name": name,
            "status": "draft",
        }
        if metadata is not None:
            payload["master_script"] = metadata
        if description is not None:
            payload["description"] = description
        if user_preferences is not None:
            payload["user_preferences"] = user_preferences
        try:
            return await self.create(payload)
        except HTTPException as exc:
            detail = str(exc.detail).lower()
            if "owner_id" in detail or "column name" in detail or 'column "name"' in detail:
                self._log_info("Retrying project create with legacy payload", user_id=str(user_id))
                legacy_payload = payload.copy()
                legacy_payload.pop("owner_id", None)
                legacy_payload.pop("name", None)
                return await self.create(legacy_payload)
            raise

    async def update_project(
        self,
        project_id: UUID,
        name: str | None = None,
        description: str | None = None,
        status_value: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._log_info("Updating project", project_id=str(project_id))
        payload: dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
            payload["title"] = name
        if status_value is not None:
            payload["status"] = status_value
        if description is not None:
            payload["description"] = description
        if metadata is not None:
            payload["master_script"] = metadata

        if not payload:
            self._log_debug("No update payload provided for project", project_id=str(project_id))
            project = await self.get_by_id(project_id)
            if project is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Project not found",
                )
            return project

        try:
            return await self.update(project_id, payload)
        except HTTPException as exc:
            detail = str(exc.detail).lower()
            if "column name" in detail or 'column "name"' in detail:
                self._log_info(
                    "Retrying project update with legacy payload", project_id=str(project_id)
                )
                legacy_payload = payload.copy()
                legacy_payload.pop("name", None)
                return await self.update(project_id, legacy_payload)
            raise

    async def get_with_details(self, project_id: UUID) -> dict[str, Any] | None:
        self._log_debug("Fetching project with details", project_id=str(project_id))
        try:
            try:
                project_response = (
                    self._table()
                    .select("*, assets(*), shots(*), activity_log(*), conversation_messages(*)")
                    .eq("id", str(project_id))
                    .execute()
                )
            except Exception:
                project_response = (
                    self._table()
                    .select("*, assets(*), shots(*), activity_log(*), chat_messages(*)")
                    .eq("id", str(project_id))
                    .execute()
                )
            if not project_response.data:
                return None
            return self._parse_record(project_response.data[0])
        except Exception as e:
            self._log_exception("get_with_details", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def update_status(self, project_id: UUID, status: str) -> dict[str, Any]:
        self._log_info("Updating project status", project_id=str(project_id), status=status)
        return await self.update(project_id, {"status": status})

    async def update_phase(self, project_id: UUID, phase: int) -> dict[str, Any]:
        self._log_info("Updating project phase", project_id=str(project_id), phase=phase)
        return await self.update(project_id, {"current_phase": phase})

    async def save_idea_document(
        self, project_id: UUID, idea_doc: dict[str, Any]
    ) -> dict[str, Any]:
        self._log_info("Saving idea document", project_id=str(project_id))
        return await self.update(project_id, {"idea_document": idea_doc})

    async def save_creative_brief(self, project_id: UUID, brief: dict[str, Any]) -> dict[str, Any]:
        self._log_info("Saving creative brief", project_id=str(project_id))
        return await self.update(project_id, {"creative_brief": brief})

    async def save_master_script(self, project_id: UUID, script: dict[str, Any]) -> dict[str, Any]:
        self._log_info("Saving master script", project_id=str(project_id))
        return await self.update(project_id, {"master_script": script})

    async def get_stats(self, user_id: UUID) -> dict[str, Any]:
        self._log_debug("Fetching project stats", user_id=str(user_id))
        try:
            projects = await self.get_by_user(user_id)
            total_projects = len(projects)
            by_status: dict[str, int] = {}
            for project in projects:
                s = project.get("status", "unknown")
                by_status[s] = by_status.get(s, 0) + 1
            return {
                "total_projects": total_projects,
                "by_status": by_status,
                "projects": projects,
            }
        except Exception as e:
            self._log_exception("get_stats", e, user_id=str(user_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class ChatRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "conversation_messages")

    def _conversation_table(self):
        return self._table()

    def _legacy_chat_table(self):
        try:
            return self.admin_client.table("chat_messages")
        except RuntimeError:
            return self.client.table("chat_messages")

    def _select_with_fallback(self, query_factory):
        try:
            return query_factory(self._conversation_table()).execute()
        except Exception:
            self._log_debug("Falling back to legacy chat table for select")
            return query_factory(self._legacy_chat_table()).execute()

    def _insert_with_fallback(self, data: dict[str, Any]):
        try:
            return self._conversation_table().insert(data).execute()
        except Exception:
            self._log_debug("Falling back to legacy chat table for insert")
            return self._legacy_chat_table().insert(data).execute()

    def _delete_with_fallback(self, project_id: UUID):
        try:
            self._conversation_table().delete().eq("project_id", str(project_id)).execute()
            return
        except Exception:
            self._log_debug(
                "Falling back to legacy chat table for delete", project_id=str(project_id)
            )
            self._legacy_chat_table().delete().eq("project_id", str(project_id)).execute()

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        parsed = record.copy()
        if parsed.get("role") in {"ai", "assistant_ai"}:
            parsed["role"] = "assistant"
        return parsed

    async def get_messages(
        self, project_id: UUID, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        self._log_debug(
            "Fetching chat messages", project_id=str(project_id), limit=limit, offset=offset
        )
        try:
            response = self._select_with_fallback(
                lambda table: (
                    table.select("*")
                    .eq("project_id", str(project_id))
                    .order("created_at", desc=False)
                    .range(offset, offset + limit - 1)
                )
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "get_messages", e, project_id=str(project_id), limit=limit, offset=offset
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def count_by_project(self, project_id: UUID) -> int:
        self._log_debug("Counting chat messages", project_id=str(project_id))
        try:
            response = self._select_with_fallback(
                lambda table: table.select("id", count="exact").eq("project_id", str(project_id))
            )
            return response.count or 0
        except Exception as e:
            self._log_exception("count_by_project", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def add_message(
        self,
        project_id: UUID,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._log_info("Adding chat message", project_id=str(project_id), role=role)
        normalized_role = "assistant" if role == "ai" else role
        data = {
            "project_id": str(project_id),
            "role": normalized_role,
            "content": content,
            "metadata": metadata or {},
        }
        try:
            response = self._insert_with_fallback(data)
            if response.data:
                return self._parse_record(response.data[0])
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to add message",
            )
        except Exception as e:
            self._log_exception("add_message", e, project_id=str(project_id), role=role)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def clear_messages(self, project_id: UUID) -> None:
        self._log_info("Clearing chat messages", project_id=str(project_id))
        try:
            self._delete_with_fallback(project_id)
        except Exception as e:
            self._log_exception("clear_messages", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_conversation_context(
        self, project_id: UUID, limit: int = 10
    ) -> list[dict[str, Any]]:
        self._log_debug("Fetching conversation context", project_id=str(project_id), limit=limit)
        try:
            response = self._select_with_fallback(
                lambda table: (
                    table.select("*")
                    .eq("project_id", str(project_id))
                    .order("created_at", desc=True)
                    .limit(limit)
                )
            )
            return [self._parse_record(row) for row in reversed(response.data)]
        except Exception as e:
            self._log_exception(
                "get_conversation_context", e, project_id=str(project_id), limit=limit
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class AssetRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "assets")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        metadata = record.get("metadata") or {}
        status_value = metadata.get("status")
        if not status_value:
            status_value = "complete" if record.get("approved") else "pending"

        return {
            "id": record.get("id"),
            "project_id": record.get("project_id"),
            "asset_type": record.get("asset_type"),
            "status": status_value,
            "file_url": record.get("file_url") or record.get("file_path"),
            "thumbnail_url": metadata.get("thumbnail_url"),
            "generation_prompt": record.get("generation_prompt"),
            "full_generation_prompt": record.get("full_generation_prompt"),
            "quality_score": record.get("quality_score"),
            "qc_history": record.get("qc_history") or [],
            "metadata": metadata,
            "shot_id": metadata.get("shot_id"),
            "character_id": metadata.get("character_id"),
            "location_id": metadata.get("location_id"),
            "created_at": record.get("created_at"),
            "updated_at": record.get("updated_at"),
        }

    async def get_by_project(
        self, project_id: UUID, asset_type: str | None = None
    ) -> list[dict[str, Any]]:
        self._log_debug(
            "Fetching assets by project", project_id=str(project_id), asset_type=asset_type
        )
        try:
            query = self._table().select("*").eq("project_id", str(project_id))
            if asset_type:
                query = query.eq("asset_type", asset_type)
            response = query.execute()
            rows = [self._parse_record(row) for row in response.data]
            return rows
        except Exception as e:
            self._log_exception(
                "get_by_project", e, project_id=str(project_id), asset_type=asset_type
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_by_projects(
        self,
        project_ids: list[UUID],
        asset_type: str | None = None,
    ) -> list[dict[str, Any]]:
        self._log_debug(
            "Fetching assets by projects",
            project_count=len(project_ids),
            asset_type=asset_type,
        )
        if not project_ids:
            return []
        try:
            query = self._table().select("*").in_("project_id", [str(pid) for pid in project_ids])
            if asset_type:
                query = query.eq("asset_type", asset_type)
            response = query.execute()
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "get_by_projects",
                e,
                project_count=len(project_ids),
                asset_type=asset_type,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def create_asset(
        self,
        project_id: UUID,
        asset_type: str,
        file_url: str | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        self._log_info("Creating asset", project_id=str(project_id), asset_type=asset_type)
        normalized_status = kwargs.pop("status", "complete" if file_url else "pending")
        normalized_metadata = metadata or {}
        normalized_metadata.setdefault("status", normalized_status)
        normalized_metadata.setdefault("shot_id", kwargs.pop("shot_id", None))
        normalized_metadata.setdefault("character_id", kwargs.pop("character_id", None))
        normalized_metadata.setdefault("location_id", kwargs.pop("location_id", None))

        data = {
            "project_id": str(project_id),
            "asset_id": kwargs.pop("asset_id", str(uuid4())),
            "asset_type": asset_type,
            "file_path": file_url or "",
            "approved": normalized_status in {"complete", "completed", "approved"},
            "metadata": normalized_metadata,
            **kwargs,
        }
        return await self.create(data)

    async def approve(self, asset_id: UUID) -> dict[str, Any]:
        self._log_info("Approving asset", asset_id=str(asset_id))
        existing = await self.get_by_id(asset_id)
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

        metadata = existing.get("metadata") or {}
        metadata["status"] = "approved"
        return await self.update(asset_id, {"approved": True, "metadata": metadata})

    async def update_asset(self, asset_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info("Updating asset", asset_id=str(asset_id), keys=sorted(data.keys()))
        existing = await self.get_by_id(asset_id)
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

        metadata = (existing.get("metadata") or {}).copy()
        payload: dict[str, Any] = {}

        if "status" in data:
            status_value = str(data["status"])
            metadata["status"] = status_value
            payload["approved"] = status_value in {"complete", "completed", "approved"}
        if "file_url" in data:
            payload["file_path"] = data["file_url"] or ""
        if "thumbnail_url" in data:
            metadata["thumbnail_url"] = data["thumbnail_url"]
        if "generation_prompt" in data:
            payload["generation_prompt"] = data["generation_prompt"]
        if "full_generation_prompt" in data:
            payload["full_generation_prompt"] = data["full_generation_prompt"]
        if "quality_score" in data:
            payload["quality_score"] = data["quality_score"]
        if "qc_history" in data:
            payload["qc_history"] = data["qc_history"] or []

        for key in ("shot_id", "character_id", "location_id"):
            if key in data:
                metadata[key] = data[key]

        if "metadata" in data and isinstance(data["metadata"], dict):
            metadata.update(data["metadata"])

        payload["metadata"] = metadata
        return await self.update(asset_id, payload)

    async def get_pending_approvals(self, project_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching pending asset approvals", project_id=str(project_id))
        try:
            assets = await self.get_by_project(project_id)
            return [a for a in assets if a.get("status") == "pending_approval"]
        except Exception as e:
            self._log_exception("get_pending_approvals", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def batch_update_status(
        self,
        asset_ids: list[UUID],
        status_value: str,
    ) -> list[dict[str, Any]]:
        self._log_info(
            "Batch updating asset status", asset_count=len(asset_ids), status=status_value
        )
        try:
            updated: list[dict[str, Any]] = []
            for asset_id in asset_ids:
                updated.append(await self.update_asset(asset_id, {"status": status_value}))
            return updated
        except Exception as e:
            self._log_exception(
                "batch_update_status", e, asset_count=len(asset_ids), status=status_value
            )
            raise HTTPException(
                status_code=500,
                detail=f"Database error: {str(e)}",
            )


class ShotRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "shots")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(record.get("id")),
            "project_id": record.get("project_id"),
            "shot_id": record.get("shot_id"),
            "shot_type": record.get("shot_type"),
            "duration_seconds": record.get("duration_seconds"),
            "camera_movement": record.get("camera_movement"),
            "characters_present": record.get("characters_present") or [],
            "location_id": record.get("location_id"),
            "action_description": record.get("action_description"),
            "status": record.get("status") or "pending",
            "order_index": record.get("order_index") or 0,
            # New prompt columns for export
            "shot_prompt": record.get("shot_prompt"),
            "frame_generation_prompt": record.get("frame_generation_prompt"),
            "animation_prompt": record.get("animation_prompt"),
            "start_frame_id": record.get("start_frame_id"),
            "video_clip_id": record.get("video_clip_id"),
            # File URLs from metadata
            "file_url": (record.get("metadata") or {}).get("file_url"),
            "thumbnail_url": (record.get("metadata") or {}).get("thumbnail_url"),
            "shot": {
                "shot_id": record.get("shot_id"),
                "shot_type": record.get("shot_type"),
                "duration_seconds": record.get("duration_seconds"),
                "camera_movement": record.get("camera_movement"),
                "characters_present": record.get("characters_present") or [],
                "location_id": record.get("location_id"),
                "props_present": record.get("props_present") or [],
                "action_description": record.get("action_description"),
                "dialogue": record.get("dialogue") or [],
                "emotional_beat": record.get("emotional_beat"),
                "generation_strategy": record.get("generation_strategy") or {},
                "continuity_notes": record.get("continuity_notes") or [],
                "transition_out": record.get("transition_out"),
                "sfx_cues": record.get("sfx_cues") or [],
                "status": record.get("status") or "pending",
                "order_index": record.get("order_index") or 0,
            },
            "created_at": record.get("created_at"),
            "updated_at": record.get("updated_at"),
        }

    async def get_by_project(self, project_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching shots by project", project_id=str(project_id))
        try:
            response = (
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("order_index", desc=False)
                .execute()
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def update_status(self, shot_id: UUID, status: str) -> dict[str, Any]:
        self._log_info("Updating shot status", shot_id=str(shot_id), status=status)
        return await self.update(shot_id, {"status": status})

    async def get_by_shot_ref(self, shot_ref: str) -> dict[str, Any] | None:
        self._log_debug("Fetching shot by reference", shot_ref=shot_ref)
        try:
            response = self._table().select("*").eq("id", shot_ref).limit(1).execute()
            if response.data:
                return self._parse_record(response.data[0])

            response = self._table().select("*").eq("shot_id", shot_ref).limit(1).execute()
            if response.data:
                return self._parse_record(response.data[0])

            return None
        except Exception as e:
            self._log_exception("get_by_shot_ref", e, shot_ref=shot_ref)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def update_shot(self, shot_ref: str, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info("Updating shot", shot_ref=shot_ref, keys=sorted(data.keys()))
        shot = await self.get_by_shot_ref(shot_ref)
        if shot is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shot not found")

        shot_id = UUID(shot["id"])
        payload: dict[str, Any] = {}
        for key in (
            "duration_seconds",
            "camera_movement",
            "action_description",
            "order_index",
            "status",
            "shot_prompt",
            "frame_generation_prompt",
            "animation_prompt",
            "start_frame_id",
            "video_clip_id",
        ):
            if key in data and data[key] is not None:
                payload[key] = data[key]

        metadata = (shot.get("metadata") or {}).copy()
        if "file_url" in data and data["file_url"] is not None:
            metadata["file_url"] = data["file_url"]
        if "thumbnail_url" in data and data["thumbnail_url"] is not None:
            metadata["thumbnail_url"] = data["thumbnail_url"]
        if metadata:
            payload["metadata"] = metadata

        if not payload:
            return shot

        return await self.update(shot_id, payload)

    async def batch_create(
        self, project_id: UUID, shots: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        self._log_info("Batch creating shots", project_id=str(project_id), shot_count=len(shots))
        try:
            records = []
            for idx, shot in enumerate(shots):
                continuity_notes = shot.get("continuity_notes")
                if isinstance(continuity_notes, list):
                    continuity_notes = "\n".join(str(note) for note in continuity_notes)

                record = {
                    "project_id": str(project_id),
                    "shot_id": shot.get("shot_id") or f"shot_{idx + 1}",
                    "shot_type": shot.get("shot_type") or "medium_shot",
                    "duration_seconds": float(
                        shot.get("duration_seconds") or shot.get("duration") or 4.0
                    ),
                    "camera_movement": shot.get("camera_movement"),
                    "characters_present": (
                        shot.get("characters_present") or shot.get("characters") or []
                    ),
                    "location_id": shot.get("location_id"),
                    "props_present": shot.get("props_present") or [],
                    "action_description": shot.get("action_description") or shot.get("description"),
                    "dialogue": shot.get("dialogue") or [],
                    "emotional_beat": shot.get("emotional_beat"),
                    "generation_strategy": shot.get("generation_strategy") or {},
                    "continuity_notes": continuity_notes,
                    "transition_out": shot.get("transition_out") or "cut",
                    "sfx_cues": shot.get("sfx_cues") or [],
                    "order_index": (
                        shot.get("order_index") if shot.get("order_index") is not None else idx
                    ),
                    "status": shot.get("status") or "pending",
                }
                records.append(record)
            response = self._table().insert(records).execute()
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "batch_create", e, project_id=str(project_id), shot_count=len(shots)
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_generation_queue(self, project_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching shot generation queue", project_id=str(project_id))
        try:
            response = (
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .eq("status", "pending")
                .order("order_index", desc=False)
                .execute()
            )
            return response.data
        except Exception as e:
            self._log_exception("get_generation_queue", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class ActivityLogRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "activity_log")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def log(
        self,
        project_id: UUID,
        event_type: str,
        category: str,
        message: str,
        details: dict[str, Any] | None = None,
        user_id: UUID | None = None,
    ) -> dict[str, Any]:
        self._log_info(
            "Creating activity log",
            project_id=str(project_id),
            event_type=event_type,
            category=category,
        )
        data = {
            "project_id": str(project_id),
            "event_type": event_type,
            "category": category,
            "message": message,
            "details": details or {},
        }
        if user_id:
            data["user_id"] = str(user_id)
        return await self.create(data)

    async def get_recent(self, project_id: UUID, limit: int = 50) -> list[dict[str, Any]]:
        self._log_debug("Fetching recent activity logs", project_id=str(project_id), limit=limit)
        try:
            response = (
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return response.data
        except Exception as e:
            self._log_exception("get_recent", e, project_id=str(project_id), limit=limit)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class ExportRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "exports")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def create_export(
        self,
        project_id: UUID,
        format: str,
        resolution: str,
    ) -> dict[str, Any]:
        self._log_info(
            "Creating export job", project_id=str(project_id), format=format, resolution=resolution
        )
        return await self.create(
            {
                "project_id": str(project_id),
                "status": "pending",
                "progress": 0.0,
                "format": format,
                "resolution": resolution,
                "output_url": None,
                "error_message": None,
            }
        )

    async def get_by_project(
        self,
        project_id: UUID,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        self._log_debug("Fetching exports by project", project_id=str(project_id), limit=limit)
        try:
            response = (
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id), limit=limit)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class PipelinePromptRepository(BaseRepository[dict[str, Any]]):
    """Repository for storing and retrieving all pipeline prompts for export."""

    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "pipeline_prompts")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": record.get("id"),
            "project_id": record.get("project_id"),
            "phase": record.get("phase"),
            "prompt_type": record.get("prompt_type"),
            "entity_id": record.get("entity_id"),
            "entity_type": record.get("entity_type"),
            "prompt_text": record.get("prompt_text"),
            "metadata": record.get("metadata") or {},
            "created_at": record.get("created_at"),
        }

    async def save_prompt(
        self,
        project_id: UUID,
        phase: str,
        prompt_type: str,
        prompt_text: str,
        entity_id: str | None = None,
        entity_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Save a pipeline prompt for later export."""
        self._log_info(
            "Saving pipeline prompt",
            project_id=str(project_id),
            phase=phase,
            prompt_type=prompt_type,
            entity_id=entity_id,
        )
        data = {
            "project_id": str(project_id),
            "phase": phase,
            "prompt_type": prompt_type,
            "prompt_text": prompt_text,
            "entity_id": entity_id,
            "entity_type": entity_type,
            "metadata": metadata or {},
        }
        return await self.create(data)

    async def get_by_project(
        self,
        project_id: UUID,
        phase: str | None = None,
        prompt_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get all prompts for a project, optionally filtered by phase/type."""
        self._log_debug(
            "Fetching pipeline prompts",
            project_id=str(project_id),
            phase=phase,
            prompt_type=prompt_type,
        )
        try:
            query = self._table().select("*").eq("project_id", str(project_id))
            if phase:
                query = query.eq("phase", phase)
            if prompt_type:
                query = query.eq("prompt_type", prompt_type)
            response = query.order("created_at", desc=False).execute()
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "get_by_project",
                e,
                project_id=str(project_id),
                phase=phase,
                prompt_type=prompt_type,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_by_entity(
        self,
        project_id: UUID,
        entity_id: str,
        entity_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get all prompts for a specific entity (shot, character, etc.)."""
        self._log_debug(
            "Fetching prompts by entity",
            project_id=str(project_id),
            entity_id=entity_id,
            entity_type=entity_type,
        )
        try:
            query = (
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .eq("entity_id", entity_id)
            )
            if entity_type:
                query = query.eq("entity_type", entity_type)
            response = query.order("created_at", desc=False).execute()
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "get_by_entity", e, project_id=str(project_id), entity_id=entity_id
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def delete_by_project(self, project_id: UUID) -> None:
        """Delete all prompts for a project (used during cleanup)."""
        self._log_info("Deleting pipeline prompts", project_id=str(project_id))
        try:
            self._table().delete().eq("project_id", str(project_id)).execute()
        except Exception as e:
            self._log_exception("delete_by_project", e, project_id=str(project_id))
            # Don't raise - this is cleanup


def get_pipeline_prompt_repository() -> PipelinePromptRepository:
    return PipelinePromptRepository(get_supabase())


def get_user_repository() -> UserRepository:
    return UserRepository(get_supabase())


def get_project_repository() -> ProjectRepository:
    return ProjectRepository(get_supabase())


def get_chat_repository() -> ChatRepository:
    return ChatRepository(get_supabase())


def get_asset_repository() -> AssetRepository:
    return AssetRepository(get_supabase())


def get_shot_repository() -> ShotRepository:
    return ShotRepository(get_supabase())


def get_activity_log_repository() -> ActivityLogRepository:
    return ActivityLogRepository(get_supabase())


def get_export_repository() -> ExportRepository:
    return ExportRepository(get_supabase())


class GenerationAttemptRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "generation_attempts")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def create_attempt(self, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info(
            "Creating generation attempt",
            project_id=str(data.get("project_id")),
            shot_id=str(data.get("shot_id") or ""),
        )
        return await self.create(data)

    async def get_by_project(self, project_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching generation attempts", project_id=str(project_id))
        try:
            response = (
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=False)
                .execute()
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class PromptVersionRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "prompt_versions")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def create_version(self, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info(
            "Creating prompt version",
            project_id=str(data.get("project_id")),
            prompt_id=str(data.get("prompt_id") or ""),
        )
        return await self.create(data)

    async def get_by_project(self, project_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching prompt versions", project_id=str(project_id))
        try:
            response = (
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=False)
                .execute()
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class PipelineAuditRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "pipeline_audit_log")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def create_entry(self, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info(
            "Creating pipeline audit entry",
            project_id=str(data.get("project_id")),
            phase=str(data.get("phase")),
            action=str(data.get("action")),
        )
        return await self.create(data)

    async def get_by_project(self, project_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching pipeline audit entries", project_id=str(project_id))
        try:
            response = (
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=False)
                .execute()
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


def get_generation_attempt_repository() -> GenerationAttemptRepository:
    return GenerationAttemptRepository(get_supabase())


def get_prompt_version_repository() -> PromptVersionRepository:
    return PromptVersionRepository(get_supabase())


def get_pipeline_audit_repository() -> PipelineAuditRepository:
    return PipelineAuditRepository(get_supabase())


# ============================================================================
# BILLING REPOSITORIES
# ============================================================================


class SubscriptionPlanRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "subscription_plans")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def get_active_plans(self) -> list[dict[str, Any]]:
        self._log_debug("Fetching active subscription plans")
        try:
            response = (
                self._table()
                .select("*")
                .eq("is_active", True)
                .order("sort_order", desc=False)
                .execute()
            )
            return response.data
        except Exception as e:
            self._log_exception("get_active_plans", e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_by_tier(self, tier: str) -> dict[str, Any] | None:
        self._log_debug("Fetching subscription plan by tier", tier=tier)
        try:
            response = self._table().select("*").eq("tier", tier).eq("is_active", True).execute()
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_by_tier", e, tier=tier)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


class SubscriptionRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "user_subscriptions")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def get_by_user(self, user_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching subscriptions by user", user_id=str(user_id))
        try:
            response = (
                self._table()
                .select("*, plan:plan_id(*)")
                .eq("user_id", str(user_id))
                .order("created_at", desc=True)
                .execute()
            )
            return response.data
        except Exception as e:
            self._log_exception("get_by_user", e, user_id=str(user_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_active_subscription(self, user_id: UUID) -> dict[str, Any] | None:
        self._log_debug("Fetching active subscription", user_id=str(user_id))
        try:
            response = (
                self._table()
                .select("*, plan:plan_id(*)")
                .eq("user_id", str(user_id))
                .in_("status", ["active", "trialing", "past_due"])
                .order("created_at", desc=True)
                .limit(1)
                .execute()
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_active_subscription", e, user_id=str(user_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_by_stripe_id(self, stripe_subscription_id: str) -> dict[str, Any] | None:
        self._log_debug(
            "Fetching subscription by stripe id", stripe_subscription_id=stripe_subscription_id
        )
        try:
            response = (
                self._table()
                .select("*")
                .eq("stripe_subscription_id", stripe_subscription_id)
                .execute()
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception(
                "get_by_stripe_id", e, stripe_subscription_id=stripe_subscription_id
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def update_status(self, subscription_id: UUID, status: str) -> dict[str, Any]:
        self._log_info(
            "Updating subscription status", subscription_id=str(subscription_id), status=status
        )
        return await self.update(subscription_id, {"status": status})

    async def cancel_subscription(
        self, subscription_id: UUID, cancel_at_period_end: bool = True
    ) -> dict[str, Any]:
        self._log_info(
            "Cancelling subscription",
            subscription_id=str(subscription_id),
            cancel_at_period_end=cancel_at_period_end,
        )
        data: dict[str, Any] = {"cancel_at_period_end": cancel_at_period_end}
        if not cancel_at_period_end:
            data["canceled_at"] = None
        else:
            data["canceled_at"] = datetime.now(UTC).isoformat()
        return await self.update(subscription_id, data)


class PaymentMethodRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "payment_methods")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def get_by_user(self, user_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching payment methods by user", user_id=str(user_id))
        try:
            response = (
                self._table()
                .select("*")
                .eq("user_id", str(user_id))
                .order("is_default", desc=True)
                .order("created_at", desc=True)
                .execute()
            )
            return response.data
        except Exception as e:
            self._log_exception("get_by_user", e, user_id=str(user_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_default(self, user_id: UUID) -> dict[str, Any] | None:
        self._log_debug("Fetching default payment method", user_id=str(user_id))
        try:
            response = (
                self._table()
                .select("*")
                .eq("user_id", str(user_id))
                .eq("is_default", True)
                .limit(1)
                .execute()
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_default", e, user_id=str(user_id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def set_default(self, payment_method_id: UUID, user_id: UUID) -> dict[str, Any]:
        self._log_info(
            "Setting default payment method",
            payment_method_id=str(payment_method_id),
            user_id=str(user_id),
        )
        try:
            # First, unset any existing default
            existing_default = await self.get_default(user_id)
            if existing_default:
                await self.update(UUID(existing_default["id"]), {"is_default": False})

            # Set the new default
            return await self.update(payment_method_id, {"is_default": True})
        except Exception as e:
            self._log_exception(
                "set_default", e, payment_method_id=str(payment_method_id), user_id=str(user_id)
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def create_payment_method(self, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info("Creating payment method", user_id=str(user_id), keys=sorted(data.keys()))
        # If this is the first payment method, make it default
        existing = await self.get_by_user(user_id)
        if not existing:
            data["is_default"] = True

        data["user_id"] = str(user_id)
        return await self.create(data)


class InvoiceRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "invoices")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def get_by_user(
        self, user_id: UUID, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        self._log_debug(
            "Fetching invoices by user", user_id=str(user_id), limit=limit, offset=offset
        )
        try:
            response = (
                self._table()
                .select("*")
                .eq("user_id", str(user_id))
                .order("invoice_date", desc=True)
                .range(offset, offset + limit - 1)
                .execute()
            )
            return response.data
        except Exception as e:
            self._log_exception("get_by_user", e, user_id=str(user_id), limit=limit, offset=offset)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_recent(self, user_id: UUID, limit: int = 10) -> list[dict[str, Any]]:
        self._log_debug("Fetching recent invoices", user_id=str(user_id), limit=limit)
        try:
            response = (
                self._table()
                .select("*")
                .eq("user_id", str(user_id))
                .order("invoice_date", desc=True)
                .limit(limit)
                .execute()
            )
            return response.data
        except Exception as e:
            self._log_exception("get_recent", e, user_id=str(user_id), limit=limit)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )

    async def get_by_stripe_id(self, stripe_invoice_id: str) -> dict[str, Any] | None:
        self._log_debug("Fetching invoice by stripe id", stripe_invoice_id=stripe_invoice_id)
        try:
            response = (
                self._table().select("*").eq("stripe_invoice_id", stripe_invoice_id).execute()
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_by_stripe_id", e, stripe_invoice_id=stripe_invoice_id)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}",
            )


# ============================================================================
# REPOSITORY FACTORY FUNCTIONS
# ============================================================================


def get_subscription_plan_repository() -> SubscriptionPlanRepository:
    return SubscriptionPlanRepository(get_supabase())


def get_subscription_repository() -> SubscriptionRepository:
    return SubscriptionRepository(get_supabase())


def get_payment_method_repository() -> PaymentMethodRepository:
    return PaymentMethodRepository(get_supabase())


def get_invoice_repository() -> InvoiceRepository:
    return InvoiceRepository(get_supabase())
