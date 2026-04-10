from __future__ import annotations

import io
from pathlib import Path
from zipfile import ZipFile

import pytest

from app.core.config import settings
from app.pipeline import phases as phases_module
from app.pipeline.phases import _write_binary_artifact
from app.services import project_export_service as export_module
from app.services.project_export_service import ProjectExportService


@pytest.mark.asyncio
async def test_project_export_service_reads_local_files_via_thread_offload(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))
    file_path = tmp_path / "sample.bin"
    file_path.write_bytes(b"sample-bytes")
    service = ProjectExportService()
    thread_calls: list[str] = []

    async def fake_to_thread(func, *args, **kwargs):  # type: ignore[no-untyped-def]
        thread_calls.append(getattr(func, "__name__", repr(func)))
        return func(*args, **kwargs)

    monkeypatch.setattr(export_module.asyncio, "to_thread", fake_to_thread)

    try:
        resolved = service._resolve_file_url(f"file://{file_path}")
        assert resolved == str(file_path.resolve())
        assert await service._fetch_file(resolved) == b"sample-bytes"
    finally:
        await service.close()

    assert thread_calls == ["read_bytes"]


@pytest.mark.asyncio
async def test_project_export_service_writes_zip_entries_via_thread_offload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = ProjectExportService()
    thread_calls: list[str] = []

    async def fake_to_thread(func, *args, **kwargs):  # type: ignore[no-untyped-def]
        thread_calls.append(getattr(func, "__name__", repr(func)))
        return func(*args, **kwargs)

    monkeypatch.setattr(export_module.asyncio, "to_thread", fake_to_thread)

    buffer = io.BytesIO()
    try:
        with ZipFile(buffer, "w") as archive:
            await service._write_zip_entry(archive, "hello.txt", "hello world")
    finally:
        await service.close()

    with ZipFile(io.BytesIO(buffer.getvalue()), "r") as archive:
        assert archive.read("hello.txt") == b"hello world"
    assert thread_calls == ["writestr"]


@pytest.mark.asyncio
async def test_pipeline_binary_artifacts_write_via_thread_offload(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    thread_calls: list[str] = []

    async def fake_to_thread(func, *args, **kwargs):  # type: ignore[no-untyped-def]
        thread_calls.append(getattr(func, "__name__", repr(func)))
        return func(*args, **kwargs)

    monkeypatch.setattr(phases_module.asyncio, "to_thread", fake_to_thread)
    monkeypatch.setattr(settings, "STORAGE_PATH", str(tmp_path))

    relative_path, size = await _write_binary_artifact(
        "project-123",
        "exports",
        "clip.mp4",
        b"video-bytes",
    )

    assert size == len(b"video-bytes")
    assert thread_calls == ["write_bytes"]
    assert (tmp_path / relative_path).read_bytes() == b"video-bytes"
