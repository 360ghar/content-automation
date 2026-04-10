from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.core.config import settings
from app.core.exceptions import RepositoryError
from app.db.protocols import BundleStoreWithQuarantine


async def _reconcile_status_hash(
    project_id: UUID,
    bundle_status: dict[str, Any],
    logger: logging.Logger,
) -> None:
    """If the bundle's status_hash differs from the DB's, sync the bundle version back to DB.

    The bundle store uses atomic filesystem writes and is always written before
    the Supabase update.  If the DB save failed (crash, network error, etc.),
    the bundle is the authoritative source.  This function detects that
    divergence via the ``status_hash`` field and overwrites the DB copy.
    """
    bundle_hash = bundle_status.get("status_hash")
    if not bundle_hash:
        return  # No hash present — skip reconciliation (legacy snapshot)

    try:
        from app.db import get_project_repository
        from app.pipeline.persistence import PipelinePersistence
        from app.pipeline.phases import PipelineStatus

        repo = get_project_repository()
        project = await repo.get(project_id)
        if not project or not project.get("pipeline_status"):
            # No DB status at all — sync bundle to DB unconditionally.
            db_hash = None
        else:
            db_hash = project["pipeline_status"].get("status_hash")

        if db_hash == bundle_hash:
            return  # Hashes match — no divergence.

        logger.warning(
            "Bundle/DB status_hash divergence detected, syncing bundle to DB",
            extra={
                "project_id": str(project_id),
                "bundle_hash": bundle_hash,
                "db_hash": db_hash,
            },
        )

        bundle_pipeline_status = PipelineStatus(**bundle_status)
        persistence = PipelinePersistence()
        update_data = {
            "pipeline_status": bundle_pipeline_status.model_dump(mode="json"),
            "status": persistence.map_phase_to_status(
                bundle_pipeline_status.current_phase,
                bundle_pipeline_status.status,
            ),
        }
        await repo.update(project_id, update_data)
        logger.info(
            "Synced bundle status to DB after hash divergence",
            extra={"project_id": str(project_id)},
        )
    except Exception:
        logger.warning(
            "Failed to reconcile status_hash divergence",
            extra={"project_id": str(project_id)},
            exc_info=True,
        )


def mark_paused_pipeline(orchestrator: Any, project_id: UUID) -> None:
    mark_paused = getattr(orchestrator, "mark_paused", None)
    if callable(mark_paused):
        mark_paused(project_id)
        return

    paused = getattr(orchestrator, "_paused", None)
    if hasattr(paused, "add"):
        paused.add(project_id)
        return

    raise AttributeError("orchestrator does not expose a paused pipeline API")


async def restore_pipelines_from_bundle_store(
    *,
    bundle_store: Any,
    orchestrator: Any,
    logger: logging.Logger,
) -> int:
    if not settings.SUPABASE_SERVICE_KEY:
        logger.warning("Skipping pipeline restore because SUPABASE_SERVICE_KEY is unavailable")
        return 0

    restored_count = 0

    for bundle in bundle_store.list_all():
        status = bundle.get("status", {})
        pipeline_status = status.get("status", "")

        if pipeline_status not in {"running", "paused", "checkpoint"}:
            continue

        project_id_str = bundle.get("project_id")
        if not project_id_str or not isinstance(project_id_str, str):
            continue

        # Validate that project_id is a well-formed UUID string
        try:
            project_id = UUID(project_id_str)
        except ValueError:
            logger.warning(
                "Skipping pipeline bundle with malformed project_id",
                extra={"project_id": project_id_str},
            )
            continue

        try:
            current_phase = status.get("current_phase")
            phase_name = current_phase if isinstance(current_phase, str) else "ideation"

            if not await orchestrator.project_exists(project_id):
                if isinstance(bundle_store, BundleStoreWithQuarantine):
                    bundle_store.quarantine(project_id, reason="orphaned_project")
                logger.info(
                    "Skipping orphaned pipeline bundle snapshot",
                    extra={
                        "project_id": str(project_id),
                        "status": pipeline_status,
                    },
                )
                continue

            # Reconcile status_hash: if bundle and DB diverge, prefer bundle.
            await _reconcile_status_hash(project_id, status, logger)

            logger.info(
                "Restoring pipeline from bundle store",
                extra={
                    "project_id": str(project_id),
                    "status": pipeline_status,
                    "phase": phase_name,
                },
            )

            if pipeline_status in {"running", "checkpoint"}:
                await orchestrator.resume_pipeline(project_id)
                restored_count += 1
            elif pipeline_status == "paused":
                mark_paused_pipeline(orchestrator, project_id)
                restored_count += 1
        except RepositoryError as exc:
            # DB is unreachable (transient). Skip this bundle so it can be
            # retried on the next server startup — do NOT quarantine.
            logger.warning(
                "Skipping pipeline restore due to database unavailability "
                "(bundle preserved for next startup)",
                extra={"project_id": project_id_str, "error": str(exc)},
            )
        except Exception as exc:  # pragma: no cover - behavior preserved from startup flow
            if (
                "No pipeline state found for project" in str(exc)
                and project_id_str
                and isinstance(bundle_store, BundleStoreWithQuarantine)
            ):
                try:
                    bundle_store.quarantine(
                        UUID(project_id_str),
                        reason="missing_pipeline_state",
                    )
                    logger.info(
                        "Quarantined stale pipeline bundle snapshot",
                        extra={"project_id": project_id_str},
                    )
                    continue
                except Exception:
                    pass
            logger.warning(
                "Failed to restore pipeline - state may be lost",
                extra={"project_id": project_id_str, "error": str(exc)},
            )

    return restored_count
