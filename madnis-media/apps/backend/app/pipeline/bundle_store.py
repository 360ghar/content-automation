from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import aiofiles

from app.core.config import settings


@dataclass
class BundleSnapshot:
    project_id: str
    saved_at: str
    status: dict[str, Any]
    context: dict[str, Any]
    reason: str
    version: int = 1


class ProductionBundleStore:
    def __init__(self) -> None:
        root = Path(settings.STORAGE_PATH).expanduser()
        if not root.is_absolute():
            root = (Path.cwd() / root).resolve()
        root.mkdir(parents=True, exist_ok=True)
        self._root = root

    def _bundle_dir(self, project_id: UUID) -> Path:
        target = self._root / "projects" / str(project_id) / "pipeline"
        target.mkdir(parents=True, exist_ok=True)
        return target

    def _latest_path(self, project_id: UUID) -> Path:
        return self._bundle_dir(project_id) / "bundle_latest.json"

    def _history_path(self, project_id: UUID) -> Path:
        return self._bundle_dir(project_id) / "snapshots"

    def save(
        self,
        project_id: UUID,
        *,
        status: dict[str, Any],
        context: dict[str, Any],
        reason: str,
    ) -> Path:
        saved_at = datetime.now(UTC).isoformat()
        snapshot = BundleSnapshot(
            project_id=str(project_id),
            saved_at=saved_at,
            status=status,
            context=context,
            reason=reason,
        )
        payload = {
            "version": snapshot.version,
            "project_id": snapshot.project_id,
            "saved_at": snapshot.saved_at,
            "reason": snapshot.reason,
            "status": snapshot.status,
            "context": snapshot.context,
        }

        latest = self._latest_path(project_id)
        latest.write_text(
            json.dumps(payload, default=str, ensure_ascii=False, sort_keys=True, indent=2)
        )

        history_dir = self._history_path(project_id)
        history_dir.mkdir(parents=True, exist_ok=True)
        safe_ts = saved_at.replace(":", "-")
        history = history_dir / f"bundle_{safe_ts}.json"
        history.write_text(
            json.dumps(payload, default=str, ensure_ascii=False, sort_keys=True, indent=2)
        )
        return latest

    async def save_async(
        self,
        project_id: UUID,
        *,
        status: dict[str, Any],
        context: dict[str, Any],
        reason: str,
    ) -> Path:
        """Async version of save() using aiofiles for non-blocking I/O."""
        saved_at = datetime.now(UTC).isoformat()
        snapshot = BundleSnapshot(
            project_id=str(project_id),
            saved_at=saved_at,
            status=status,
            context=context,
            reason=reason,
        )
        payload = {
            "version": snapshot.version,
            "project_id": snapshot.project_id,
            "saved_at": snapshot.saved_at,
            "reason": snapshot.reason,
            "status": snapshot.status,
            "context": snapshot.context,
        }

        text = json.dumps(payload, default=str, ensure_ascii=False, sort_keys=True, indent=2)

        latest = self._latest_path(project_id)
        async with aiofiles.open(latest, "w") as f:
            await f.write(text)

        history_dir = self._history_path(project_id)
        history_dir.mkdir(parents=True, exist_ok=True)
        safe_ts = saved_at.replace(":", "-")
        history = history_dir / f"bundle_{safe_ts}.json"
        async with aiofiles.open(history, "w") as f:
            await f.write(text)

        return latest

    def load(self, project_id: UUID) -> dict[str, Any] | None:
        latest = self._latest_path(project_id)
        if not latest.exists() or not latest.is_file():
            return None
        try:
            raw = json.loads(latest.read_text())
            if not isinstance(raw, dict):
                return None
            return raw
        except Exception:
            return None

    def list_all(self) -> list[dict[str, Any]]:
        """List all bundle snapshots across all projects."""
        bundles: list[dict[str, Any]] = []
        projects_dir = self._root / "projects"
        if not projects_dir.exists():
            return bundles

        for project_dir in projects_dir.iterdir():
            if not project_dir.is_dir():
                continue
            bundle_file = project_dir / "pipeline" / "bundle_latest.json"
            if not bundle_file.exists():
                continue
            try:
                raw = json.loads(bundle_file.read_text())
                if isinstance(raw, dict):
                    raw["project_id"] = project_dir.name
                    bundles.append(raw)
            except Exception:
                continue

        return bundles
