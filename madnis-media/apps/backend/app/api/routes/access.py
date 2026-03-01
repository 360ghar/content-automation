import logging
from uuid import UUID

from fastapi import HTTPException, status

from app.db import ProjectRepository, get_project_repository

logger = logging.getLogger(__name__)


async def ensure_project_access(
    project_id: UUID,
    user_id: UUID,
    project_repo: ProjectRepository | None = None,
) -> dict:
    logger.debug(
        "Ensuring project access",
        extra={"project_id": str(project_id), "user_id": str(user_id)},
    )
    repo = project_repo or get_project_repository()
    project = await repo.get_by_id(project_id)
    if project is None:
        logger.warning(
            "Project access check failed: not found", extra={"project_id": str(project_id)}
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    if UUID(str(project["owner_id"])) != user_id:
        logger.warning(
            "Project access check failed: forbidden",
            extra={"project_id": str(project_id), "user_id": str(user_id)},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )
    logger.debug("Project access granted", extra={"project_id": str(project_id)})
    return project
