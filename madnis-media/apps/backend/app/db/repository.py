from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any, Callable, Generic, TypeVar
from uuid import UUID, uuid4

from app.core.exceptions import (
    AssetNotFoundError,
    AuthenticationError,
    NotFoundError,
    ProjectNotFoundError,
    RepositoryError,
    ShotNotFoundError,
)
from app.db.row_mappers import map_asset_row, map_project_row, map_shot_row
from app.db.supabase import SupabaseClient, get_supabase
from app.utils.logger import should_emit_repository_log
from app.utils.request_context import get_request_context

ModelType = TypeVar("ModelType")
logger = logging.getLogger(__name__)

# Cap the number of concurrent synchronous Supabase calls dispatched to the
# thread pool so that a burst of requests cannot exhaust the default
# ThreadPoolExecutor (typically limited to a few dozen workers).
_DB_SEMAPHORE = asyncio.Semaphore(20)

# ---------------------------------------------------------------------------
# Dependency injection registry (replaces dynamic sys.modules["app.main"] lookup)
#
# Instead of importing the FastAPI app instance from sys.modules at runtime,
# each repository factory function is registered here.  During tests (or any
# other context that needs to swap implementations), call
# ``register_repository_override(factory_fn, replacement_fn)``.  The FastAPI
# app's ``dependency_overrides`` dict still drives the process, but it now
# populates this module-level registry explicitly (see app.main startup or
# conftest.py) instead of being introspected via a fragile module import.
# ---------------------------------------------------------------------------

_REGISTRY_OVERRIDES: dict[Callable[[], Any], Callable[[], Any]] = {}


def register_repository_override(
    factory: Callable[[], Any],
    override: Callable[[], Any],
) -> None:
    """Register an override for a repository factory function.

    This is the preferred entry-point for test fixtures and the FastAPI app
    to wire up dependency overrides without reaching into sys.modules.
    """
    _REGISTRY_OVERRIDES[factory] = override


def clear_repository_overrides() -> None:
    """Remove all registered overrides (useful between test runs)."""
    _REGISTRY_OVERRIDES.clear()


def _build_from_override(
    factory: Callable[[], Any],
    default_factory: Callable[[], Any],
) -> Any:
    override = _REGISTRY_OVERRIDES.get(factory)
    if override is not None:
        return override()
    return default_factory()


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

    def _table(self, use_admin: bool = False):
        """Get table client, preferring request-scoped RLS over admin bypass.

        Client selection rules:

        * ``use_admin=True`` or ``request_context["use_admin"]=True`` →
          admin client (RLS bypass).  Reserved for trusted background tasks.
        * Request context has a usable ``access_token`` → user-scoped client.
          If building the scoped client fails we **raise**
          :class:`AuthenticationError` rather than silently falling back to
          the admin client.  A silent fallback would elevate a malformed
          token into full service-role access.
        * No access token and no ``use_admin`` flag → anon client.  RLS
          policies apply.  This path is only safe for truly public reads.
        """
        request_context = get_request_context()

        if use_admin or request_context.get("use_admin") is True:
            client = self.admin_client
        else:
            access_token = request_context.get("access_token")
            if isinstance(access_token, str) and access_token:
                try:
                    client = self._supabase.create_user_scoped_client(access_token)
                except Exception as exc:
                    logger.warning(
                        "Failed to build request-scoped Supabase client; "
                        "rejecting request to avoid admin-client privilege "
                        "elevation",
                        extra={"table": self._table_name, "error": str(exc)},
                    )
                    raise AuthenticationError(
                        message="Authentication token could not be applied",
                    ) from exc
            else:
                # No access token available — neither a request with a token
                # nor an explicit use_admin=True call.  Default to the anon
                # client so RLS policies apply.  Callers that need to bypass
                # RLS must explicitly pass ``use_admin=True``.
                client = self.client
        return client.table(self._table_name)

    async def _execute(self, query: Any) -> Any:
        async with _DB_SEMAPHORE:
            return await asyncio.to_thread(query.execute)

    def _log_debug(self, message: str, **extra: Any) -> None:
        if should_emit_repository_log(logging.DEBUG):
            logger.debug(message, extra={"table": self._table_name, **extra})

    def _log_info(self, message: str, **extra: Any) -> None:
        if should_emit_repository_log(logging.INFO):
            logger.info(message, extra={"table": self._table_name, **extra})

    def _log_exception(self, operation: str, error: Exception, **extra: Any) -> None:
        """Log a repository exception, or log-and-re-raise framework exceptions.

        Every ``except Exception as e:`` in this file wraps the exception in a
        generic :class:`RepositoryError` (HTTP 500).  That is correct for
        PostgREST errors and network faults, but wrong for our own framework
        exceptions (:class:`AuthenticationError`, :class:`NotFoundError`,
        etc.) which already carry a meaningful HTTP status code.  If the
        error is a :class:`MadnisMediaException`, we log it as a warning
        (preserving operation context and batch details like
        ``failed_count``) and then re-raise it so it propagates through the
        generic handler unchanged and reaches the FastAPI exception
        middleware with its original status code.

        We use :func:`logger.error` / :func:`logger.warning` with an explicit
        ``exc_info`` tuple instead of :func:`logger.exception` so that
        traceback information is preserved even when this helper is called
        outside an active ``except`` block (for example, from
        :meth:`AssetRepository.batch_update_status` which gathers exceptions
        via ``asyncio.gather(return_exceptions=True)``).
        """
        # Import here to avoid a circular import with app.core.exceptions
        # which transitively references repository types.
        from app.core.exceptions import MadnisMediaException

        if isinstance(error, MadnisMediaException):
            # Log at WARNING so the repository layer still captures the
            # operation context and any batch details supplied by the
            # caller (failed_count, succeeded_count, failed_ids, etc.)
            # before the exception escapes.  Without this step framework
            # exceptions would vanish from repository-level logs entirely.
            # Use explicit exc_info so the traceback is preserved even
            # when this helper is called outside an active ``except``
            # block (see the docstring above).
            logger.warning(
                "Repository operation interrupted by framework exception",
                extra={
                    "table": self._table_name,
                    "operation": operation,
                    "error": str(error),
                    "error_type": type(error).__name__,
                    **extra,
                },
                exc_info=(type(error), error, error.__traceback__),
            )
            raise error

        logger.error(
            "Repository operation failed",
            extra={
                "table": self._table_name,
                "operation": operation,
                "error": str(error),
                **extra,
            },
            exc_info=(type(error), error, error.__traceback__),
        )

    def _repository_error(
        self,
        operation: str,
        *,
        message: str = "Persistent storage operation failed",
        **details: Any,
    ) -> RepositoryError:
        return RepositoryError(
            message=message,
            operation=operation,
            table=self._table_name,
            details=details or None,
        )

    def _record_not_found_error(self, record_id: str) -> NotFoundError:
        return NotFoundError(
            message="Record not found",
            resource_type=self._table_name,
            resource_id=record_id,
        )

    async def get_by_id(self, id: UUID) -> ModelType | None:
        self._log_debug("Fetching record by id", record_id=str(id))
        try:
            response = await self._execute(self._table().select("*").eq("id", str(id)))
            if response.data:
                self._log_debug("Record found", record_id=str(id))
                return self._parse_record(response.data[0])
            self._log_debug("Record not found", record_id=str(id))
            return None
        except Exception as e:
            self._log_exception("get_by_id", e, record_id=str(id))
            raise self._repository_error("get_by_id", record_id=str(id)) from e

    async def get(self, id: UUID) -> ModelType | None:
        return await self.get_by_id(id)

    async def get_all(
        self, limit: int = 100, offset: int = 0, order_by: str = "created_at"
    ) -> list[ModelType]:
        self._log_debug("Fetching all records", limit=limit, offset=offset, order_by=order_by)
        try:
            response = await self._execute(
                self._table()
                .select("*")
                .order(order_by, desc=True)
                .range(offset, offset + limit - 1)
            )
            parsed = [self._parse_record(row) for row in response.data]
            self._log_debug("Fetched records", count=len(parsed), limit=limit, offset=offset)
            return parsed
        except Exception as e:
            self._log_exception("get_all", e, limit=limit, offset=offset, order_by=order_by)
            raise self._repository_error(
                "get_all",
                limit=limit,
                offset=offset,
                order_by=order_by,
            ) from e

    async def create(self, data: dict[str, Any]) -> ModelType:
        self._log_info("Creating record", keys=sorted(data.keys()))
        try:
            response = await self._execute(self._table().insert(data))
            if response.data:
                self._log_info("Record created", record_id=str(response.data[0].get("id")))
                return self._parse_record(response.data[0])
            raise self._repository_error(
                "create",
                message="Failed to create record",
                keys=sorted(data.keys()),
            )
        except RepositoryError:
            raise
        except Exception as e:
            self._log_exception("create", e, keys=sorted(data.keys()))
            raise self._repository_error("create", keys=sorted(data.keys())) from e

    async def update(self, id: UUID, data: dict[str, Any]) -> ModelType:
        self._log_info("Updating record", record_id=str(id), keys=sorted(data.keys()))
        try:
            response = await self._execute(self._table().update(data).eq("id", str(id)))
            if response.data:
                self._log_info("Record updated", record_id=str(id))
                return self._parse_record(response.data[0])
            raise self._record_not_found_error(str(id))
        except NotFoundError:
            raise
        except Exception as e:
            self._log_exception("update", e, record_id=str(id), keys=sorted(data.keys()))
            raise self._repository_error(
                "update",
                record_id=str(id),
                keys=sorted(data.keys()),
            ) from e

    async def delete(self, id: UUID) -> bool:
        self._log_info("Deleting record", record_id=str(id))
        try:
            response = await self._execute(self._table().delete().eq("id", str(id)))
            deleted = len(response.data) > 0
            self._log_info("Delete operation completed", record_id=str(id), deleted=deleted)
            return deleted
        except Exception as e:
            self._log_exception("delete", e, record_id=str(id))
            raise self._repository_error("delete", record_id=str(id)) from e

    async def count(self, filters: dict[str, Any] | None = None) -> int:
        self._log_debug("Counting records", filter_keys=sorted((filters or {}).keys()))
        try:
            query = self._table().select("id", count="exact")
            if filters:
                for key, value in filters.items():
                    query = query.eq(key, value)
            response = await self._execute(query)
            count = response.count or 0
            self._log_debug("Counted records", count=count)
            return count
        except Exception as e:
            self._log_exception("count", e, filter_keys=sorted((filters or {}).keys()))
            raise self._repository_error(
                "count",
                filter_keys=sorted((filters or {}).keys()),
            ) from e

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
            response = await self._execute(
                self._table_for_context(use_admin=use_admin, user_token=user_token)
                .select("*")
                .eq("email", email)
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_by_email", e, email=email, use_admin=use_admin)
            raise self._repository_error(
                "get_by_email",
                email=email,
                use_admin=use_admin,
            ) from e

    async def get_profile(
        self,
        user_id: UUID,
        use_admin: bool = False,
        user_token: str | None = None,
    ) -> dict[str, Any] | None:
        self._log_debug("Fetching user profile", user_id=str(user_id), use_admin=use_admin)
        try:
            response = await self._execute(
                self._table_for_context(use_admin=use_admin, user_token=user_token)
                .select("*")
                .eq("id", str(user_id))
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_profile", e, user_id=str(user_id), use_admin=use_admin)
            raise self._repository_error(
                "get_profile",
                user_id=str(user_id),
                use_admin=use_admin,
            ) from e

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
            response = await self._execute(
                self._table_for_context(
                    use_admin=use_admin,
                    user_token=user_token,
                ).upsert(data)
            )
            if response.data:
                return response.data[0]
            raise self._repository_error(
                "upsert_profile",
                message="Failed to upsert profile",
                user_id=str(user_id),
                use_admin=use_admin,
            )
        except RepositoryError:
            raise
        except Exception as e:
            self._log_exception("upsert_profile", e, user_id=str(user_id), use_admin=use_admin)
            raise self._repository_error(
                "upsert_profile",
                user_id=str(user_id),
                use_admin=use_admin,
            ) from e


class ProjectRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "projects")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return map_project_row(record)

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
                .eq("user_id", str(user_id))
                .order("updated_at", desc=True)
                .range(offset, offset + limit - 1)
            )
            if status_filter:
                query = query.eq("status", status_filter)
            if search:
                escaped_search = (
                    search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                )
                query = query.ilike("title", f"%{escaped_search}%")
            response = await self._execute(query)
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
            raise self._repository_error(
                "get_by_user",
                user_id=str(user_id),
                status_filter=status_filter,
                search=search,
                limit=limit,
                offset=offset,
            ) from e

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
            query = self._table().select("id", count="exact").eq("user_id", str(user_id))
            if status_filter:
                query = query.eq("status", status_filter)
            if search:
                escaped_search = (
                    search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                )
                query = query.ilike("title", f"%{escaped_search}%")
            response = await self._execute(query)
            return response.count or 0
        except Exception as e:
            self._log_exception(
                "count_by_user",
                e,
                user_id=str(user_id),
                status_filter=status_filter,
                search=search,
            )
            raise self._repository_error(
                "count_by_user",
                user_id=str(user_id),
                status_filter=status_filter,
                search=search,
            ) from e

    async def create_project(
        self,
        user_id: UUID,
        name: str,
        description: str | None = None,
        master_script: dict[str, Any] | None = None,
        user_preferences: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create a project row.

        ``master_script`` is stored directly in the ``projects.master_script``
        JSONB column.  The parameter was previously named ``metadata`` which
        was dangerously ambiguous: callers could easily expect a generic
        metadata bag when in fact the value wholesale-replaces the pipeline's
        script state.
        """
        self._log_info("Creating project", user_id=str(user_id), project_name=name)
        payload: dict[str, Any] = {
            "user_id": str(user_id),
            "title": name,
            "status": "draft",
        }
        if master_script is not None:
            payload["master_script"] = master_script
        if description is not None:
            payload["description"] = description
        if user_preferences is not None:
            payload["user_preferences"] = user_preferences
        return await self.create(payload)

    async def update_project(
        self,
        project_id: UUID,
        name: str | None = None,
        description: str | None = None,
        status_value: str | None = None,
        master_script: dict[str, Any] | None = None,
        user_preferences: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Update a project row.

        See :meth:`create_project` for the rationale behind the
        ``master_script`` parameter name.  Passing a value here replaces the
        entire ``projects.master_script`` JSONB column.
        """
        self._log_info("Updating project", project_id=str(project_id))
        payload: dict[str, Any] = {}
        if name is not None:
            payload["title"] = name
        if status_value is not None:
            payload["status"] = status_value
        if description is not None:
            payload["description"] = description
        if master_script is not None:
            payload["master_script"] = master_script
        if user_preferences is not None:
            payload["user_preferences"] = user_preferences

        if not payload:
            self._log_debug("No update payload provided for project", project_id=str(project_id))
            project = await self.get_by_id(project_id)
            if project is None:
                raise ProjectNotFoundError(str(project_id))
            return project

        return await self.update(project_id, payload)

    async def get_with_details(self, project_id: UUID) -> dict[str, Any] | None:
        """Fetch a project and its related entities using separate queries.

        The previous implementation issued a single PostgREST query with
        embedded relations (``assets(*), shots(*), activity_log(*),
        conversation_messages(*)``).  PostgREST expands each relation as a
        sub-select and then merges the results, but in practice Supabase
        returns each embedded collection as an array column rather than a
        true SQL Cartesian product.  The concern is that the server still
        has to materialize *all* rows across all tables before filtering,
        which is expensive when a project has many shots and assets.

        This refactored version issues five targeted queries and merges the
        results in Python, keeping each query focused and predictable.
        """
        self._log_debug("Fetching project with details", project_id=str(project_id))
        try:
            project_response = await self._execute(
                self._table().select("*").eq("id", str(project_id))
            )
            if not project_response.data:
                return None

            project = self._parse_record(project_response.data[0])
            pid = str(project_id)

            # Fetch related collections in parallel to reduce total latency.
            assets_resp, shots_resp, activity_resp, messages_resp = await asyncio.gather(
                self._execute(self.admin_client.table("assets").select("*").eq("project_id", pid)),
                self._execute(
                    self.admin_client.table("shots")
                    .select("*")
                    .eq("project_id", pid)
                    .order("order_index", desc=False)
                ),
                self._execute(
                    self.admin_client.table("activity_log")
                    .select("*")
                    .eq("project_id", pid)
                    .order("created_at", desc=True)
                    .limit(100)
                ),
                self._execute(
                    self.admin_client.table("conversation_messages")
                    .select("*")
                    .eq("project_id", pid)
                    .order("created_at", desc=False)
                ),
            )

            project["assets"] = assets_resp.data or []
            project["shots"] = shots_resp.data or []
            project["activity_log"] = activity_resp.data or []
            project["conversation_messages"] = messages_resp.data or []
            return project
        except Exception as e:
            self._log_exception("get_with_details", e, project_id=str(project_id))
            raise self._repository_error("get_with_details", project_id=str(project_id)) from e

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
            response = await self._execute(
                self._table().select("status", count="exact").eq("user_id", str(user_id))
            )
            total = response.count or 0
            by_status: dict[str, int] = {}
            for row in response.data or []:
                status_value = row.get("status")
                if status_value:
                    by_status[status_value] = by_status.get(status_value, 0) + 1
            return {
                "total_projects": total,
                "by_status": by_status,
            }
        except Exception as e:
            self._log_exception("get_stats", e, user_id=str(user_id))
            raise self._repository_error("get_stats", user_id=str(user_id)) from e


class ChatRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "conversation_messages")

    def _conversation_table(self):
        return self._table()

    def _legacy_chat_table(self):
        # LEGACY FALLBACK: Some early deployments used a `chat_messages` table
        # before migration 001_core_schema.sql introduced `conversation_messages`.
        # The fallback is kept so that instances that were not cleanly re-migrated
        # from scratch continue to work.  Once all deployments have been confirmed
        # to use `conversation_messages` exclusively, this method and every call
        # to `_select_with_fallback` / `_insert_with_fallback` /
        # `_delete_with_fallback` should be removed along with the legacy table.
        try:
            return self.admin_client.table("chat_messages")
        except RuntimeError:
            return self.client.table("chat_messages")

    async def _select_with_fallback(self, query_factory):
        # Local import keeps the top of the module free of app.core.exceptions
        # to avoid a circular dependency at import time.
        from app.core.exceptions import MadnisMediaException

        try:
            return await self._execute(query_factory(self._conversation_table()))
        except MadnisMediaException:
            # Framework exceptions (AuthenticationError in particular) must
            # propagate unchanged — falling back to the legacy table would
            # route the query through admin_client and silently elevate
            # privileges, re-introducing the exact P0 that the _table()
            # refactor removed.  Only PostgREST-level errors should trigger
            # the legacy-table fallback.
            raise
        except Exception:
            self._log_debug("Falling back to legacy chat table for select")
            return await self._execute(query_factory(self._legacy_chat_table()))

    async def _insert_with_fallback(self, data: dict[str, Any]):
        from app.core.exceptions import MadnisMediaException

        try:
            return await self._execute(self._conversation_table().insert(data))
        except MadnisMediaException:
            raise
        except Exception:
            self._log_debug("Falling back to legacy chat table for insert")
            return await self._execute(self._legacy_chat_table().insert(data))

    async def _delete_with_fallback(self, project_id: UUID):
        from app.core.exceptions import MadnisMediaException

        try:
            await self._execute(
                self._conversation_table().delete().eq("project_id", str(project_id))
            )
            return
        except MadnisMediaException:
            raise
        except Exception:
            self._log_debug(
                "Falling back to legacy chat table for delete", project_id=str(project_id)
            )
            await self._execute(
                self._legacy_chat_table().delete().eq("project_id", str(project_id))
            )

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
            response = await self._select_with_fallback(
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
            raise self._repository_error(
                "get_messages",
                project_id=str(project_id),
                limit=limit,
                offset=offset,
            ) from e

    async def count_by_project(self, project_id: UUID) -> int:
        self._log_debug("Counting chat messages", project_id=str(project_id))
        try:
            response = await self._select_with_fallback(
                lambda table: table.select("id", count="exact").eq("project_id", str(project_id))
            )
            return response.count or 0
        except Exception as e:
            self._log_exception("count_by_project", e, project_id=str(project_id))
            raise self._repository_error("count_by_project", project_id=str(project_id)) from e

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
            response = await self._insert_with_fallback(data)
            if response.data:
                return self._parse_record(response.data[0])
            raise self._repository_error(
                "add_message",
                message="Failed to add message",
                project_id=str(project_id),
                role=role,
            )
        except RepositoryError:
            raise
        except Exception as e:
            self._log_exception("add_message", e, project_id=str(project_id), role=role)
            raise self._repository_error(
                "add_message",
                project_id=str(project_id),
                role=role,
            ) from e

    async def clear_messages(self, project_id: UUID) -> None:
        self._log_info("Clearing chat messages", project_id=str(project_id))
        try:
            await self._delete_with_fallback(project_id)
        except Exception as e:
            self._log_exception("clear_messages", e, project_id=str(project_id))
            raise self._repository_error("clear_messages", project_id=str(project_id)) from e

    async def get_conversation_context(
        self, project_id: UUID, limit: int = 10
    ) -> list[dict[str, Any]]:
        self._log_debug("Fetching conversation context", project_id=str(project_id), limit=limit)
        try:
            response = await self._select_with_fallback(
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
            raise self._repository_error(
                "get_conversation_context",
                project_id=str(project_id),
                limit=limit,
            ) from e


class AssetRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "assets")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return map_asset_row(record)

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
            response = await self._execute(query)
            rows = [self._parse_record(row) for row in response.data]
            return rows
        except Exception as e:
            self._log_exception(
                "get_by_project", e, project_id=str(project_id), asset_type=asset_type
            )
            raise self._repository_error(
                "get_by_project",
                project_id=str(project_id),
                asset_type=asset_type,
            ) from e

    async def get_project_stats(self, project_id: UUID) -> dict[str, Any]:
        """Return aggregate asset stats without loading full records.

        The ``assets`` table has no top-level ``status`` column — asset
        state is stored as the derived ``approved`` boolean plus a nested
        ``metadata.status`` key (see :meth:`update_asset` and
        :func:`map_asset_row`).  The previous implementation selected
        ``status`` which would return an empty column for every row
        (PostgREST returns the row with just the requested fields, so
        ``row.get("status")`` was always ``None`` and ``approved`` was
        always 0).  We now select ``approved`` directly.
        """
        self._log_debug("Fetching asset stats", project_id=str(project_id))
        try:
            response = await self._execute(
                self._table().select("approved").eq("project_id", str(project_id))
            )
            rows = response.data or []
            total = len(rows)
            approved = sum(1 for row in rows if row.get("approved") is True)
            return {
                "total_assets": total,
                "approved_assets": approved,
            }
        except Exception as e:
            self._log_exception("get_project_stats", e, project_id=str(project_id))
            raise self._repository_error("get_project_stats", project_id=str(project_id)) from e

    async def get_by_source_id(self, project_id: UUID, source_id: str) -> dict[str, Any] | None:
        """Find an asset by its metadata source_id within a project."""
        self._log_debug(
            "Fetching asset by source_id",
            project_id=str(project_id),
            source_id=source_id,
        )
        try:
            response = await self._execute(
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .contains("metadata", {"source_id": source_id})
                .limit(1)
            )
            if response.data:
                return self._parse_record(response.data[0])
            return None
        except Exception as e:
            self._log_exception(
                "get_by_source_id", e, project_id=str(project_id), source_id=source_id
            )
            raise self._repository_error(
                "get_by_source_id",
                project_id=str(project_id),
                source_id=source_id,
            ) from e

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
            response = await self._execute(query)
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "get_by_projects",
                e,
                project_count=len(project_ids),
                asset_type=asset_type,
            )
            raise self._repository_error(
                "get_by_projects",
                project_count=len(project_ids),
                asset_type=asset_type,
            ) from e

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
            raise AssetNotFoundError(str(asset_id))

        metadata = existing.get("metadata") or {}
        metadata["status"] = "approved"
        return await self.update(asset_id, {"approved": True, "metadata": metadata})

    async def update_asset(self, asset_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info("Updating asset", asset_id=str(asset_id), keys=sorted(data.keys()))
        existing = await self.get_by_id(asset_id)
        if existing is None:
            raise AssetNotFoundError(str(asset_id))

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
            raise self._repository_error(
                "get_pending_approvals",
                project_id=str(project_id),
            ) from e

    async def batch_update_status(
        self,
        asset_ids: list[UUID],
        status_value: str,
    ) -> list[dict[str, Any]]:
        """Update status for many assets, raising on any partial failure.

        The ``assets`` table has no top-level ``status`` column — asset
        status lives inside the ``metadata`` JSONB field, with a derived
        ``approved`` boolean (see :meth:`update_asset`).  There is no way
        to atomically update those two fields for many rows in a single
        PostgREST call without an RPC function, so this method falls back
        to per-row updates.

        Uses ``asyncio.gather(return_exceptions=True)`` so that **every**
        task is awaited before we inspect the results.  The old
        implementation used the default ``return_exceptions=False`` which
        fails-fast on the first exception while the remaining tasks are
        still in flight — producing a silent partial-update window that
        leaves some rows updated and others untouched, with no way for the
        caller to tell which.

        Returns the list of successfully-updated asset dicts **only if
        every update succeeded**.  If any update failed this method raises
        :class:`RepositoryError` with the first error as the cause,
        including ``succeeded_count`` and ``failed_count`` in the error
        details so callers can reconcile.

        **IMPORTANT — atomicity caveat.** This method is atomic at the
        *caller-observable* level (the caller either sees a full success
        or an error — never a partially-populated return value), but it
        is **not** atomic at the SQL level: each per-row update commits
        as a separate PostgREST request.  When this method raises, some
        asset rows may already have been written.  A truly atomic
        alternative requires a Supabase RPC function that wraps the
        logic in a single ``UPDATE`` statement using ``jsonb_set`` on
        the metadata column; until such an RPC is added, callers of
        this method that need strict rollback semantics must run their
        own reconciliation pass after catching
        :class:`RepositoryError`.  Callers that want partial-success
        semantics should call :meth:`update_asset` per row directly and
        handle failures explicitly.
        """
        self._log_info(
            "Batch updating asset status", asset_count=len(asset_ids), status=status_value
        )
        if not asset_ids:
            return []
        sem = asyncio.Semaphore(10)

        async def _update_one(asset_id: UUID) -> dict[str, Any]:
            async with sem:
                return await self.update_asset(asset_id, {"status": status_value})

        results = await asyncio.gather(
            *[_update_one(aid) for aid in asset_ids],
            return_exceptions=True,
        )

        successes: list[dict[str, Any]] = []
        failures: list[tuple[UUID, BaseException]] = []
        for asset_id, result in zip(asset_ids, results):
            if isinstance(result, BaseException):
                failures.append((asset_id, result))
            else:
                successes.append(result)

        if failures:
            failed_ids = [str(aid) for aid, _ in failures]
            first_error = failures[0][1]
            error: Exception = (
                first_error
                if isinstance(first_error, Exception)
                else RuntimeError(str(first_error))
            )
            # Log directly here instead of calling ``_log_exception`` so
            # that the batch-scoped details (failed_count, succeeded_count,
            # failed_ids) are captured in the repository log AND the
            # caller always receives a batch-level RepositoryError with
            # those counts.  Routing through ``_log_exception`` would
            # re-raise framework exceptions like AuthenticationError
            # before the ``raise self._repository_error(...)`` below
            # could fire, which would hide the partial-success state from
            # the caller.  The ``from error`` chain keeps the original
            # framework exception visible via ``__cause__`` for debugging.
            logger.error(
                "Repository batch operation failed",
                extra={
                    "table": self._table_name,
                    "operation": "batch_update_status",
                    "asset_count": len(asset_ids),
                    "failed_count": len(failures),
                    "succeeded_count": len(successes),
                    "status": status_value,
                    "failed_ids": failed_ids,
                    "error": str(error),
                    "error_type": type(error).__name__,
                },
                exc_info=(type(error), error, error.__traceback__),
            )
            raise self._repository_error(
                "batch_update_status",
                asset_count=len(asset_ids),
                failed_count=len(failures),
                succeeded_count=len(successes),
                failed_ids=failed_ids,
                status=status_value,
            ) from error

        return successes


class ShotRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "shots")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return map_shot_row(record)

    async def get_by_project(self, project_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching shots by project", project_id=str(project_id))
        try:
            response = await self._execute(
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("order_index", desc=False)
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id))
            raise self._repository_error("get_by_project", project_id=str(project_id)) from e

    async def get_project_stats(self, project_id: UUID) -> dict[str, Any]:
        """Return aggregate shot stats without loading full records."""
        self._log_debug("Fetching shot stats", project_id=str(project_id))
        try:
            response = await self._execute(
                self._table().select("status,duration_seconds").eq("project_id", str(project_id))
            )
            total = len(response.data)
            completed = sum(
                1 for row in response.data if row.get("status") in {"complete", "completed"}
            )
            duration = sum(float(row.get("duration_seconds") or 0) for row in response.data)
            return {
                "total_shots": total,
                "completed_shots": completed,
                "duration_seconds": duration,
            }
        except Exception as e:
            self._log_exception("get_project_stats", e, project_id=str(project_id))
            raise self._repository_error("get_project_stats", project_id=str(project_id)) from e

    async def update_status(self, shot_id: UUID, status: str) -> dict[str, Any]:
        self._log_info("Updating shot status", shot_id=str(shot_id), status=status)
        return await self.update(shot_id, {"status": status})

    async def get_by_shot_ref(self, shot_ref: str) -> dict[str, Any] | None:
        self._log_debug("Fetching shot by reference", shot_ref=shot_ref)
        try:
            response = await self._execute(self._table().select("*").eq("id", shot_ref).limit(1))
            if response.data:
                return self._parse_record(response.data[0])

            response = await self._execute(
                self._table().select("*").eq("shot_id", shot_ref).limit(1)
            )
            if response.data:
                return self._parse_record(response.data[0])

            return None
        except Exception as e:
            self._log_exception("get_by_shot_ref", e, shot_ref=shot_ref)
            raise self._repository_error("get_by_shot_ref", shot_ref=shot_ref) from e

    async def update_shot(self, shot_ref: str, data: dict[str, Any]) -> dict[str, Any]:
        self._log_info("Updating shot", shot_ref=shot_ref, keys=sorted(data.keys()))
        shot = await self.get_by_shot_ref(shot_ref)
        if shot is None:
            raise ShotNotFoundError(shot_ref)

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
            response = await self._execute(self._table().insert(records))
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "batch_create", e, project_id=str(project_id), shot_count=len(shots)
            )
            raise self._repository_error(
                "batch_create",
                project_id=str(project_id),
                shot_count=len(shots),
            ) from e

    async def get_generation_queue(self, project_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching shot generation queue", project_id=str(project_id))
        try:
            response = await self._execute(
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .eq("status", "pending")
                .order("order_index", desc=False)
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_generation_queue", e, project_id=str(project_id))
            raise self._repository_error(
                "get_generation_queue",
                project_id=str(project_id),
            ) from e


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
            response = await self._execute(
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=True)
                .limit(limit)
            )
            return response.data
        except Exception as e:
            self._log_exception("get_recent", e, project_id=str(project_id), limit=limit)
            raise self._repository_error(
                "get_recent",
                project_id=str(project_id),
                limit=limit,
            ) from e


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
            response = await self._execute(
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=True)
                .limit(limit)
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id), limit=limit)
            raise self._repository_error(
                "get_by_project",
                project_id=str(project_id),
                limit=limit,
            ) from e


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
            response = await self._execute(query.order("created_at", desc=False))
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception(
                "get_by_project",
                e,
                project_id=str(project_id),
                phase=phase,
                prompt_type=prompt_type,
            )
            raise self._repository_error(
                "get_by_project",
                project_id=str(project_id),
                phase=phase,
                prompt_type=prompt_type,
            ) from e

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
            response = await self._execute(query.order("created_at", desc=False))
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_entity", e, project_id=str(project_id), entity_id=entity_id)
            raise self._repository_error(
                "get_by_entity",
                project_id=str(project_id),
                entity_id=entity_id,
                entity_type=entity_type,
            ) from e

    async def delete_by_project(self, project_id: UUID) -> None:
        """Delete all prompts for a project (used during cleanup).

        This is a best-effort cleanup path — failures are logged and
        swallowed.  We deliberately do NOT call ``self._log_exception``
        because that helper re-raises framework exceptions
        (``AuthenticationError`` etc.) to preserve HTTP status codes on
        the request path.  For this cleanup method we want strict
        fire-and-forget semantics, so we log directly with an explicit
        ``exc_info`` tuple and never re-raise.
        """
        self._log_info("Deleting pipeline prompts", project_id=str(project_id))
        try:
            await self._execute(self._table().delete().eq("project_id", str(project_id)))
        except Exception as e:
            logger.warning(
                "Repository cleanup failed (swallowed)",
                extra={
                    "table": self._table_name,
                    "operation": "delete_by_project",
                    "project_id": str(project_id),
                    "error": str(e),
                    "error_type": type(e).__name__,
                },
                exc_info=(type(e), e, e.__traceback__),
            )
            # Don't raise - this is cleanup


def get_pipeline_prompt_repository() -> PipelinePromptRepository:
    return _build_from_override(
        get_pipeline_prompt_repository,
        lambda: PipelinePromptRepository(get_supabase()),
    )


def get_user_repository() -> UserRepository:
    return _build_from_override(
        get_user_repository,
        lambda: UserRepository(get_supabase()),
    )


def get_project_repository() -> ProjectRepository:
    return _build_from_override(
        get_project_repository,
        lambda: ProjectRepository(get_supabase()),
    )


def get_chat_repository() -> ChatRepository:
    return _build_from_override(
        get_chat_repository,
        lambda: ChatRepository(get_supabase()),
    )


def get_asset_repository() -> AssetRepository:
    return _build_from_override(
        get_asset_repository,
        lambda: AssetRepository(get_supabase()),
    )


def get_shot_repository() -> ShotRepository:
    return _build_from_override(
        get_shot_repository,
        lambda: ShotRepository(get_supabase()),
    )


def get_activity_log_repository() -> ActivityLogRepository:
    return _build_from_override(
        get_activity_log_repository,
        lambda: ActivityLogRepository(get_supabase()),
    )


def get_export_repository() -> ExportRepository:
    return _build_from_override(
        get_export_repository,
        lambda: ExportRepository(get_supabase()),
    )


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
            response = await self._execute(
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=False)
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id))
            raise self._repository_error("get_by_project", project_id=str(project_id)) from e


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
            response = await self._execute(
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=False)
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id))
            raise self._repository_error("get_by_project", project_id=str(project_id)) from e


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
            response = await self._execute(
                self._table()
                .select("*")
                .eq("project_id", str(project_id))
                .order("created_at", desc=False)
            )
            return [self._parse_record(row) for row in response.data]
        except Exception as e:
            self._log_exception("get_by_project", e, project_id=str(project_id))
            raise self._repository_error("get_by_project", project_id=str(project_id)) from e


def get_generation_attempt_repository() -> GenerationAttemptRepository:
    return _build_from_override(
        get_generation_attempt_repository,
        lambda: GenerationAttemptRepository(get_supabase()),
    )


def get_prompt_version_repository() -> PromptVersionRepository:
    return _build_from_override(
        get_prompt_version_repository,
        lambda: PromptVersionRepository(get_supabase()),
    )


def get_pipeline_audit_repository() -> PipelineAuditRepository:
    return _build_from_override(
        get_pipeline_audit_repository,
        lambda: PipelineAuditRepository(get_supabase()),
    )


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
            response = await self._execute(
                self._table().select("*").eq("is_active", True).order("sort_order", desc=False)
            )
            return response.data
        except Exception as e:
            self._log_exception("get_active_plans", e)
            raise self._repository_error("get_active_plans") from e

    async def get_by_tier(self, tier: str) -> dict[str, Any] | None:
        self._log_debug("Fetching subscription plan by tier", tier=tier)
        try:
            response = await self._execute(
                self._table().select("*").eq("tier", tier).eq("is_active", True)
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_by_tier", e, tier=tier)
            raise self._repository_error("get_by_tier", tier=tier) from e


class SubscriptionRepository(BaseRepository[dict[str, Any]]):
    def __init__(self, supabase: SupabaseClient = get_supabase()):
        super().__init__(supabase, "user_subscriptions")

    def _parse_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return record

    async def get_by_user(self, user_id: UUID) -> list[dict[str, Any]]:
        self._log_debug("Fetching subscriptions by user", user_id=str(user_id))
        try:
            response = await self._execute(
                self._table()
                .select("*, plan:plan_id(*)")
                .eq("user_id", str(user_id))
                .order("created_at", desc=True)
            )
            return response.data
        except Exception as e:
            self._log_exception("get_by_user", e, user_id=str(user_id))
            raise self._repository_error("get_by_user", user_id=str(user_id)) from e

    async def get_active_subscription(self, user_id: UUID) -> dict[str, Any] | None:
        self._log_debug("Fetching active subscription", user_id=str(user_id))
        try:
            response = await self._execute(
                self._table()
                .select("*, plan:plan_id(*)")
                .eq("user_id", str(user_id))
                .in_("status", ["active", "trialing", "past_due"])
                .order("created_at", desc=True)
                .limit(1)
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_active_subscription", e, user_id=str(user_id))
            raise self._repository_error(
                "get_active_subscription",
                user_id=str(user_id),
            ) from e

    async def get_by_stripe_id(self, stripe_subscription_id: str) -> dict[str, Any] | None:
        self._log_debug(
            "Fetching subscription by stripe id", stripe_subscription_id=stripe_subscription_id
        )
        try:
            response = await self._execute(
                self._table().select("*").eq("stripe_subscription_id", stripe_subscription_id)
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception(
                "get_by_stripe_id", e, stripe_subscription_id=stripe_subscription_id
            )
            raise self._repository_error(
                "get_by_stripe_id",
                stripe_subscription_id=stripe_subscription_id,
            ) from e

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
            response = await self._execute(
                self._table()
                .select("*")
                .eq("user_id", str(user_id))
                .order("is_default", desc=True)
                .order("created_at", desc=True)
            )
            return response.data
        except Exception as e:
            self._log_exception("get_by_user", e, user_id=str(user_id))
            raise self._repository_error("get_by_user", user_id=str(user_id)) from e

    async def get_default(self, user_id: UUID) -> dict[str, Any] | None:
        self._log_debug("Fetching default payment method", user_id=str(user_id))
        try:
            response = await self._execute(
                self._table()
                .select("*")
                .eq("user_id", str(user_id))
                .eq("is_default", True)
                .limit(1)
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_default", e, user_id=str(user_id))
            raise self._repository_error("get_default", user_id=str(user_id)) from e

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
            raise self._repository_error(
                "set_default",
                payment_method_id=str(payment_method_id),
                user_id=str(user_id),
            ) from e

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
            response = await self._execute(
                self._table()
                .select("*")
                .eq("user_id", str(user_id))
                .order("invoice_date", desc=True)
                .range(offset, offset + limit - 1)
            )
            return response.data
        except Exception as e:
            self._log_exception("get_by_user", e, user_id=str(user_id), limit=limit, offset=offset)
            raise self._repository_error(
                "get_by_user",
                user_id=str(user_id),
                limit=limit,
                offset=offset,
            ) from e

    async def get_recent(self, user_id: UUID, limit: int = 10) -> list[dict[str, Any]]:
        self._log_debug("Fetching recent invoices", user_id=str(user_id), limit=limit)
        try:
            response = await self._execute(
                self._table()
                .select("*")
                .eq("user_id", str(user_id))
                .order("invoice_date", desc=True)
                .limit(limit)
            )
            return response.data
        except Exception as e:
            self._log_exception("get_recent", e, user_id=str(user_id), limit=limit)
            raise self._repository_error(
                "get_recent",
                user_id=str(user_id),
                limit=limit,
            ) from e

    async def get_by_stripe_id(self, stripe_invoice_id: str) -> dict[str, Any] | None:
        self._log_debug("Fetching invoice by stripe id", stripe_invoice_id=stripe_invoice_id)
        try:
            response = await self._execute(
                self._table().select("*").eq("stripe_invoice_id", stripe_invoice_id)
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as e:
            self._log_exception("get_by_stripe_id", e, stripe_invoice_id=stripe_invoice_id)
            raise self._repository_error(
                "get_by_stripe_id",
                stripe_invoice_id=stripe_invoice_id,
            ) from e


# ============================================================================
# REPOSITORY FACTORY FUNCTIONS
# ============================================================================


def get_subscription_plan_repository() -> SubscriptionPlanRepository:
    return _build_from_override(
        get_subscription_plan_repository,
        lambda: SubscriptionPlanRepository(get_supabase()),
    )


def get_subscription_repository() -> SubscriptionRepository:
    return _build_from_override(
        get_subscription_repository,
        lambda: SubscriptionRepository(get_supabase()),
    )


def get_payment_method_repository() -> PaymentMethodRepository:
    return _build_from_override(
        get_payment_method_repository,
        lambda: PaymentMethodRepository(get_supabase()),
    )


def get_invoice_repository() -> InvoiceRepository:
    return _build_from_override(
        get_invoice_repository,
        lambda: InvoiceRepository(get_supabase()),
    )
