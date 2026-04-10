import gc
import os
import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

load_dotenv(Path(__file__).parent.parent / ".env.test", override=True)

TEST_EMAIL = os.environ.get("TEST_EMAIL", "test@example.com")
TEST_PASSWORD = os.environ.get("TEST_PASSWORD", "password123")

from app.core.config import settings
from app.core.rate_limit import rate_limiter
from app.db import (
    get_activity_log_repository,
    get_asset_repository,
    get_chat_repository,
    get_export_repository,
    get_project_repository,
    get_shot_repository,
    get_supabase,
    get_user_repository,
)
from app.db.repository import (
    clear_repository_overrides,
    register_repository_override,
)
from app.db.supabase import (
    clear_supabase_overrides,
    register_supabase_override,
)
from app.main import app
from tests.fakes import FakeRegistry

# ---------------------------------------------------------------------------
# Session-scoped TestClient — the app starts once for the entire test run.
# ---------------------------------------------------------------------------

_registry = FakeRegistry()


def _install_overrides() -> None:
    """Wire fake repositories into both FastAPI DI and the module-level registry."""
    overrides = {
        get_supabase: lambda: _registry.supabase,
        get_user_repository: lambda: _registry.users,
        get_project_repository: lambda: _registry.projects,
        get_chat_repository: lambda: _registry.chat,
        get_asset_repository: lambda: _registry.assets,
        get_shot_repository: lambda: _registry.shots,
        get_export_repository: lambda: _registry.exports,
        get_activity_log_repository: lambda: _registry.activity,
    }
    app.dependency_overrides.update(overrides)
    app.state.fake_supabase = _registry.supabase
    app.state.fake_projects = _registry.projects

    # Populate the module-level registry so repository factory functions
    # (which may run outside FastAPI DI, e.g. in background tasks) resolve
    # to the same fake implementations.
    clear_repository_overrides()
    clear_supabase_overrides()
    for factory, override in overrides.items():
        register_repository_override(factory, override)
        register_supabase_override(factory, override)

    # Also patch module-level references that bypass FastAPI DI
    import app.api.routes.access as _access_mod
    import app.api.routes.ws as _ws_mod

    _ws_mod.get_supabase = lambda: _registry.supabase
    _access_mod.get_project_repository = lambda: _registry.projects


@pytest.fixture(scope="session")
def _app_client() -> Generator[TestClient, None, None]:
    """Session-scoped TestClient — the FastAPI lifespan runs exactly once."""
    # Use a temp dir for STORAGE_PATH so lifespan doesn't scan real bundles.
    with tempfile.TemporaryDirectory(prefix="madnis_test_") as tmp:
        settings.STORAGE_PATH = tmp
        settings.PIPELINE_AUTO_RESUME_ON_STARTUP = False
        settings.LOG_SESSION_FILE_ENABLED = False

        _install_overrides()

        with TestClient(app) as tc:
            yield tc

        app.dependency_overrides.clear()
        clear_repository_overrides()
        clear_supabase_overrides()
        if hasattr(app.state, "fake_supabase"):
            del app.state.fake_supabase
        if hasattr(app.state, "fake_projects"):
            del app.state.fake_projects


# ---------------------------------------------------------------------------
# Function-scoped client — resets fake state before each test.
# ---------------------------------------------------------------------------


@pytest.fixture
def client(_app_client: TestClient) -> Generator[TestClient, None, None]:
    """Function-scoped client that resets fake state for test isolation."""
    _registry.reset()
    rate_limiter.reset()
    _install_overrides()
    yield _app_client


# ---------------------------------------------------------------------------
# Autouse cleanup — runs after every test to clear global singletons.
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _reset_global_state():
    """Clear accumulated singleton state between tests to prevent memory growth."""
    yield

    # --- PipelineOrchestrator singleton ---
    import app.pipeline.orchestrator as _orch_mod

    orch = _orch_mod._pipeline_orchestrator
    if orch is not None:
        for task in list(orch._running_pipelines.values()):
            task.cancel()
        orch._running_pipelines.clear()
        orch._cancelled.clear()
        orch._paused.clear()
        orch._resume_events.clear()
        orch._context_store.clear()
        orch._context_timestamps.clear()
        orch._cost_trackers.clear()
    _orch_mod._pipeline_orchestrator = None

    # --- WebSocket ConnectionManager ---
    from app.utils.websocket import manager

    manager.active_connections.clear()
    manager._user_connections.clear()
    manager._connection_metadata.clear()
    manager._event_buffer.clear()
    manager._event_buffer_updated_at.clear()
    manager._buffer_miss_log_cache.clear()

    # --- Logger color cache ---
    from app.utils.logger import _module_color_cache

    _module_color_cache.clear()

    # --- Force GC to reclaim cyclic references ---
    gc.collect()
