"""Distributed pipeline lock using Supabase database."""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.core.exceptions import PipelineLockLost

logger = logging.getLogger(__name__)

LOCK_STALE_SECONDS = 300  # 5 minutes

# Exception names that indicate a unique-constraint conflict from the underlying
# PostgREST / Supabase client.  We match on the class name (not substring of the
# message) so locale / library message format changes don't break detection.
# See postgrest-py and supabase-py for the typical APIError classes.
_CONFLICT_EXCEPTION_NAMES = {"APIError", "PostgrestAPIError"}
# PostgreSQL error code for unique_violation is 23505.  Supabase APIError
# exposes this via the ``.code`` attribute when available.
_PG_UNIQUE_VIOLATION_CODE = "23505"


def _is_conflict_error(exc: Exception) -> bool:
    """Return True if ``exc`` looks like a unique-constraint conflict.

    We avoid importing postgrest exception classes directly because they live in
    a transitive dependency and the exact import path has changed across
    supabase-py versions.  Instead we check (a) the class name, (b) an explicit
    ``code`` attribute for Postgres error 23505, and (c) as a last resort the
    well-known substrings ``duplicate`` / ``conflict`` / ``unique`` in the error
    message.  Every check is defensive against missing attributes.
    """

    if exc.__class__.__name__ in _CONFLICT_EXCEPTION_NAMES:
        code = getattr(exc, "code", None)
        # Some wrappers set .code to the PG SQLSTATE string; others set it to a
        # high-level string like 'duplicate_key'.  Either signal is enough.
        if isinstance(code, str) and (
            code == _PG_UNIQUE_VIOLATION_CODE or "duplicate" in code.lower()
        ):
            return True
        # Check Supabase APIError.json() style `details`
        details = getattr(exc, "details", None)
        if isinstance(details, str) and "already exists" in details.lower():
            return True

    message = str(exc).lower()
    return (
        "duplicate key" in message
        or "already exists" in message
        or "unique constraint" in message
        or "23505" in message
    )


class PipelineLock:
    """Advisory lock via a ``pipeline_locks`` table row.

    Callers must invoke :meth:`heartbeat` periodically while holding the lock.
    If the heartbeat returns ``False`` (zero rows updated), the lock has been
    reclaimed by another instance and the caller **must** abort cleanly to
    avoid concurrent execution.  Callers that need a loud signal can call
    :meth:`assert_owned` which raises :class:`PipelineLockLost` instead of
    returning ``False``.
    """

    def __init__(self, supabase_client):
        self._client = supabase_client
        self._instance_id = str(uuid.uuid4())

    async def acquire(self, project_id: UUID) -> bool:
        """Try to acquire the pipeline lock for a project.

        Returns ``True`` if acquired.  Returns ``False`` only on genuine
        conflicts (another instance already holds a non-stale lock).  All other
        errors (network, auth, serialization) are re-raised so callers can
        distinguish "couldn't acquire" from "don't know".
        """
        now = datetime.now(timezone.utc)
        stale_threshold = (now - timedelta(seconds=LOCK_STALE_SECONDS)).isoformat()

        # First, clean up any stale lock.  This is idempotent and safe to race
        # with other instances: at most one insert below will succeed thanks to
        # the PRIMARY KEY on project_id.
        try:
            self._client.admin_client.from_("pipeline_locks").delete().eq(
                "project_id", str(project_id)
            ).lt("heartbeat_at", stale_threshold).execute()
        except Exception as exc:
            logger.warning("Failed to purge stale pipeline lock for %s: %s", project_id, exc)
            # Continue to the insert anyway — if a non-stale lock exists the
            # insert will fail with a conflict, which is what we want.

        # Now try to insert a new lock.  A non-stale lock held by another
        # instance produces a PRIMARY KEY conflict, which we translate to
        # "return False" (lock held).  Any other exception bubbles up so the
        # caller knows the acquire attempt was inconclusive.
        try:
            result = (
                self._client.admin_client.from_("pipeline_locks")
                .insert(
                    {
                        "project_id": str(project_id),
                        "locked_by": self._instance_id,
                        "locked_at": now.isoformat(),
                        "heartbeat_at": now.isoformat(),
                    },
                )
                .execute()
            )
        except Exception as exc:
            if _is_conflict_error(exc):
                logger.debug("Pipeline lock held by another instance for %s", project_id)
                return False
            logger.error(
                "Pipeline lock acquire failed with non-conflict error for %s: %s",
                project_id,
                exc,
            )
            raise

        acquired = bool(result.data)
        if acquired:
            logger.info(
                "Pipeline lock acquired",
                extra={"project_id": str(project_id), "instance": self._instance_id},
            )
        return acquired

    async def release(self, project_id: UUID) -> None:
        """Release the pipeline lock (only if we own it)."""
        try:
            self._client.admin_client.from_("pipeline_locks").delete().eq(
                "project_id", str(project_id)
            ).eq("locked_by", self._instance_id).execute()
        except Exception as exc:
            logger.warning("Failed to release pipeline lock for %s: %s", project_id, exc)

    async def heartbeat(self, project_id: UUID) -> bool:
        """Update the heartbeat timestamp for our lock.

        Returns ``True`` if the lock is still owned by this instance (one row
        updated), ``False`` if the lock was reclaimed by another instance (zero
        rows updated).  Callers MUST check the return value and abort pipeline
        execution if it is ``False``; see :meth:`assert_owned` for a version
        that raises instead.
        """
        try:
            response = (
                self._client.admin_client.from_("pipeline_locks")
                .update({"heartbeat_at": datetime.now(timezone.utc).isoformat()})
                .eq("project_id", str(project_id))
                .eq("locked_by", self._instance_id)
                .execute()
            )
        except Exception as exc:
            # A transient error is NOT proof we've lost the lock, so we return
            # True to let the caller keep running.  The next heartbeat attempt
            # will re-check.  The warning makes this visible in logs.
            logger.warning("Heartbeat update failed for pipeline lock on %s: %s", project_id, exc)
            return True

        rows = response.data or []
        if not rows:
            logger.error(
                "Pipeline lock heartbeat found zero rows — lock was reclaimed by another instance",
                extra={"project_id": str(project_id), "instance": self._instance_id},
            )
            return False
        return True

    async def assert_owned(self, project_id: UUID) -> None:
        """Heartbeat-and-assert helper.

        Calls :meth:`heartbeat` and raises :class:`PipelineLockLost` if the
        lock is no longer owned by this instance.  Use this in orchestrator
        loops that want to fail fast on takeover.
        """
        alive = await self.heartbeat(project_id)
        if not alive:
            raise PipelineLockLost(project_id=str(project_id))
