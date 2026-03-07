from __future__ import annotations

import logging
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.utils.logger import (
    FileLogFormatter,
    _reset_file_logging_guard,
    build_session_log_filename,
    setup_console_logging,
    setup_file_logging,
    setup_logging,
)
from app.utils.request_context import clear_request_context, set_request_context


def test_file_log_formatter_handles_float_milliseconds() -> None:
    formatter = FileLogFormatter()
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="hello",
        args=(),
        exc_info=None,
    )
    record.created = 1_700_000_000.0
    record.msecs = 12.75

    timestamp = formatter.formatTime(record, "%Y-%m-%d %H:%M:%S")

    assert timestamp.endswith(",012")


def test_build_session_log_filename_uses_timestamp_only() -> None:
    started_at = datetime(2026, 3, 7, 15, 30, 45, 123456)

    first = build_session_log_filename(started_at)
    second = build_session_log_filename(started_at)

    assert first == "20260307_153045_123456.log"
    assert second == "20260307_153045_123456.log"
    assert "/" not in first
    assert ":" not in first


def test_setup_logging_writes_without_request_context_to_session_file(tmp_path: Path) -> None:
    setup_logging(
        level=logging.INFO,
        log_file_enabled=False,
        log_session_file_enabled=True,
        log_sessions_dir=str(tmp_path),
        log_file_path=str(tmp_path / "legacy-app.log"),
        session_started_at=datetime(2026, 3, 7, 15, 30, 45, 123456),
    )

    logger = logging.getLogger("tests.session_file")
    clear_request_context()
    logger.info("session log without request context")

    log_files = sorted(tmp_path.glob("*.log"))
    assert [file.name for file in log_files] == ["20260307_153045_123456.log"]
    assert "session log without request context" in log_files[0].read_text(encoding="utf-8")

    root_handlers = logging.getLogger().handlers
    rotating_handlers = [handler for handler in root_handlers if isinstance(handler, RotatingFileHandler)]
    assert rotating_handlers


def test_request_logging_middleware_uses_one_session_log_file_per_server_run(
    tmp_path: Path,
    client: TestClient,
) -> None:
    settings.APP_ENV = "production"
    setup_logging(
        level=logging.INFO,
        log_file_enabled=False,
        log_session_file_enabled=True,
        log_sessions_dir=str(tmp_path),
        log_file_path=str(tmp_path / "legacy-app.log"),
        session_started_at=datetime(2026, 3, 7, 15, 30, 45, 123456),
    )

    first = client.get("/health")
    second = client.get("/health")

    assert first.status_code == 200
    assert second.status_code == 200

    log_files = sorted(tmp_path.glob("*.log"))
    assert len(log_files) == 1
    assert log_files[0].name == "20260307_153045_123456.log"
    assert all(file.name != "legacy-app.log" for file in log_files)
    log_text = log_files[0].read_text(encoding="utf-8")
    assert log_text.count("Request completed") == 2
    assert "request_id=" in log_text
    assert "path=/health" in log_text


def test_session_log_includes_startup_and_shutdown_messages(tmp_path: Path) -> None:
    settings.APP_ENV = "production"
    setup_logging(
        level=logging.INFO,
        log_file_enabled=False,
        log_session_file_enabled=True,
        log_sessions_dir=str(tmp_path),
        log_file_path=str(tmp_path / "legacy-app.log"),
        session_started_at=datetime(2026, 3, 7, 15, 30, 45, 123456),
    )

    with TestClient(app) as local_client:
        response = local_client.get("/health")
        assert response.status_code == 200

    log_file = tmp_path / "20260307_153045_123456.log"
    log_text = log_file.read_text(encoding="utf-8")

    assert "Starting Madnis Media" in log_text
    assert "Shutting down application..." in log_text


@pytest.fixture(autouse=True)
def restore_logging_environment() -> None:
    original_app_env = settings.APP_ENV
    clear_request_context()
    try:
        yield
    finally:
        settings.APP_ENV = original_app_env
        clear_request_context()


def test_local_request_logging_is_compact_for_session_logs(
    tmp_path: Path,
    client: TestClient,
) -> None:
    settings.APP_ENV = "development"
    setup_logging(
        level=logging.INFO,
        log_file_enabled=False,
        log_session_file_enabled=True,
        log_sessions_dir=str(tmp_path),
        log_file_path=str(tmp_path / "legacy-app.log"),
        session_started_at=datetime(2026, 3, 7, 15, 30, 45, 123456),
    )

    response = client.get("/health?foo=bar")

    assert response.status_code == 200
    assert response.headers["X-Request-ID"]

    log_text = (tmp_path / "20260307_153045_123456.log").read_text(encoding="utf-8")
    assert "GET /health -> 200 (" in log_text
    assert "request_id=" not in log_text
    assert "client_ip=" not in log_text
    assert "query_keys=" not in log_text
    assert "user_agent=" not in log_text
    assert "referer=" not in log_text
    assert "referrer=" not in log_text


def test_local_logging_keeps_explicit_non_request_metadata(tmp_path: Path) -> None:
    settings.APP_ENV = "development"
    setup_logging(
        level=logging.INFO,
        log_file_enabled=False,
        log_session_file_enabled=True,
        log_sessions_dir=str(tmp_path),
        log_file_path=str(tmp_path / "legacy-app.log"),
        session_started_at=datetime(2026, 3, 7, 15, 30, 45, 123456),
    )

    set_request_context(
        {
            "request_id": "req-123",
            "method": "GET",
            "path": "/projects/1",
            "client_ip": "127.0.0.1",
        }
    )
    logging.getLogger("tests.local_metadata").info(
        "Project updated",
        extra={"project_id": "project-123", "phase": "render"},
    )

    log_text = (tmp_path / "20260307_153045_123456.log").read_text(encoding="utf-8")
    assert "Project updated | phase=render project_id=project-123" in log_text
    assert "request_id=" not in log_text
    assert "client_ip=" not in log_text
    assert "path=/projects/1" not in log_text


def test_production_request_logging_keeps_structured_request_metadata(
    tmp_path: Path,
    client: TestClient,
) -> None:
    settings.APP_ENV = "production"
    setup_logging(
        level=logging.INFO,
        log_file_enabled=False,
        log_session_file_enabled=True,
        log_sessions_dir=str(tmp_path),
        log_file_path=str(tmp_path / "legacy-app.log"),
        session_started_at=datetime(2026, 3, 7, 15, 30, 45, 123456),
    )

    response = client.get("/health?foo=bar")

    assert response.status_code == 200
    log_text = (tmp_path / "20260307_153045_123456.log").read_text(encoding="utf-8")
    assert "Request completed" in log_text
    assert "request_id=" in log_text
    assert "client_ip=" in log_text
    assert "path=/health" in log_text
    assert "query_keys=['foo']" in log_text


def test_setup_file_logging_guard_prevents_duplicate_files(tmp_path: Path) -> None:
    """Verify that setup_file_logging is a no-op on second call (guard active)."""
    _reset_file_logging_guard()
    setup_console_logging(level=logging.INFO)

    setup_file_logging(
        log_file_enabled=False,
        log_session_file_enabled=True,
        log_sessions_dir=str(tmp_path),
        session_started_at=datetime(2026, 3, 7, 15, 30, 45, 100000),
    )
    # Second call with different timestamp — should be a no-op
    setup_file_logging(
        log_file_enabled=False,
        log_session_file_enabled=True,
        log_sessions_dir=str(tmp_path),
        session_started_at=datetime(2026, 3, 7, 15, 30, 45, 200000),
    )

    log_files = sorted(tmp_path.glob("*.log"))
    assert len(log_files) == 1
    assert log_files[0].name == "20260307_153045_100000.log"
