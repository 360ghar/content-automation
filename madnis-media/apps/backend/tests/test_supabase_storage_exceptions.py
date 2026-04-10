from __future__ import annotations

import pytest

from app.core.exceptions import StorageConfigurationError, StorageError
from app.db.supabase import SupabaseClient, get_supabase_admin, supabase_client


class _ExplodingBucket:
    def upload(self, *_args, **_kwargs):
        raise RuntimeError("upload failed")


class _ExplodingStorage:
    def from_(self, _bucket: str):
        return _ExplodingBucket()


class _ExplodingAdminClient:
    storage = _ExplodingStorage()


@pytest.mark.asyncio
async def test_upload_file_wraps_failures_in_storage_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = SupabaseClient()
    monkeypatch.setattr(client, "_admin_client", _ExplodingAdminClient())

    with pytest.raises(StorageError) as exc_info:
        await client.upload_file("exports", "broken.zip", b"payload", "application/zip")

    assert exc_info.value.details["bucket"] == "exports"
    assert exc_info.value.details["path"] == "broken.zip"


def test_get_supabase_admin_requires_configured_admin_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(supabase_client, "_admin_client", None)

    with pytest.raises(StorageConfigurationError):
        get_supabase_admin()
