from __future__ import annotations

from uuid import uuid4

import pytest

from app.core.exceptions import AssetNotFoundError, RepositoryError, ShotNotFoundError
from app.db.repository import AssetRepository, BaseRepository, ShotRepository


class _ExplodingQuery:
    def execute(self):
        raise RuntimeError("db offline")


class _ExplodingTable:
    def select(self, *_args, **_kwargs):
        return _ExplodingQuery()


class _ExplodingSupabase:
    @property
    def client(self):
        return self

    @property
    def admin_client(self):
        return self

    def table(self, _name: str):
        return _ExplodingTable()


class _MinimalRepository(BaseRepository[dict[str, str]]):
    def _parse_record(self, record):
        return record


class _MissingAssetRepository(AssetRepository):
    async def get_by_id(self, _asset_id):
        return None


class _MissingShotRepository(ShotRepository):
    async def get_by_shot_ref(self, _shot_ref: str):
        return None


@pytest.mark.asyncio
async def test_base_repository_wraps_storage_failures_in_repository_error() -> None:
    repo = _MinimalRepository(_ExplodingSupabase(), "widgets")

    with pytest.raises(RepositoryError) as exc_info:
        await repo.get_by_id(uuid4())

    assert exc_info.value.details["table"] == "widgets"
    assert exc_info.value.details["operation"] == "get_by_id"


@pytest.mark.asyncio
async def test_update_asset_raises_asset_not_found_error() -> None:
    repo = _MissingAssetRepository()

    with pytest.raises(AssetNotFoundError):
        await repo.update_asset(uuid4(), {"status": "approved"})


@pytest.mark.asyncio
async def test_update_shot_raises_shot_not_found_error() -> None:
    repo = _MissingShotRepository()

    with pytest.raises(ShotNotFoundError):
        await repo.update_shot("shot-404", {"status": "complete"})
