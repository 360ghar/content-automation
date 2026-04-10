from __future__ import annotations

from uuid import uuid4

import pytest

from app.core.exceptions import ProjectNotFoundError
from app.services.project_details_service import ProjectDetailsService


class MissingProjectRepository:
    async def get_by_id(self, _project_id):
        return None


@pytest.mark.asyncio
async def test_get_project_details_raises_project_not_found_error() -> None:
    service = ProjectDetailsService(project_repo=MissingProjectRepository())

    with pytest.raises(ProjectNotFoundError, match="Project not found"):
        await service.get_project_details(uuid4())
