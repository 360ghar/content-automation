"""Distributed pipeline lock using Supabase database."""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from uuid import UUID

logger = logging.getLogger(__name__)

LOCK_STALE_SECONDS = 300  # 5 minutes


class PipelineLock:
    """Advisory lock via a pipeline_locks table row."""

    def __init__(self, supabase_client):
        self._client = supabase_client
        self._instance_id = str(uuid.uuid4())

    async def acquire(self, project_id: UUID) -> bool:
        """Try to acquire the pipeline lock for a project. Returns True if acquired."""
        now = datetime.now(timezone.utc)
        stale_threshold = (now - timedelta(seconds=LOCK_STALE_SECONDS)).isoformat()

        try:
            # First, try to delete any stale lock
            self._client.admin_client.from_("pipeline_locks").delete().eq(
                "project_id", str(project_id)
            ).lt("heartbeat_at", stale_threshold).execute()

            # Now try to insert a new lock (fails if a non-stale lock exists)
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

            acquired = bool(result.data)
            if acquired:
                logger.info(
                    "Pipeline lock acquired",
                    extra={"project_id": str(project_id), "instance": self._instance_id},
                )
            return acquired
        except Exception as exc:
            # Insert conflict means another instance holds the lock
            exc_str = str(exc).lower()
            if "duplicate" in exc_str or "conflict" in exc_str or "unique" in exc_str:
                logger.debug("Pipeline lock held by another instance for %s", project_id)
                return False
            logger.warning("Failed to acquire pipeline lock for %s: %s", project_id, exc)
            return False

    async def release(self, project_id: UUID) -> None:
        """Release the pipeline lock (only if we own it)."""
        try:
            self._client.admin_client.from_("pipeline_locks").delete().eq(
                "project_id", str(project_id)
            ).eq("locked_by", self._instance_id).execute()
        except Exception as exc:
            logger.warning("Failed to release pipeline lock for %s: %s", project_id, exc)

    async def heartbeat(self, project_id: UUID) -> None:
        """Update heartbeat timestamp (only for our lock)."""
        try:
            self._client.admin_client.from_("pipeline_locks").update(
                {"heartbeat_at": datetime.now(timezone.utc).isoformat()}
            ).eq("project_id", str(project_id)).eq("locked_by", self._instance_id).execute()
        except Exception as exc:
            logger.debug("Failed to update lock heartbeat for %s: %s", project_id, exc)
