from __future__ import annotations

import asyncio
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from app.core.config import settings


@dataclass
class BundleSnapshot:
    project_id: str
    saved_at: str
    status: dict[str, Any]
    context: dict[str, Any]
    reason: str
    revision: int = 0
    checksum: str = ""
    version: int = 2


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

    def _quarantine_path(self, project_id: UUID) -> Path:
        return self._bundle_dir(project_id) / "quarantine"

    def _serialize_snapshot(
        self,
        project_id: UUID,
        *,
        status: dict[str, Any],
        context: dict[str, Any],
        reason: str,
    ) -> tuple[dict[str, Any], str]:
        saved_at = datetime.now(UTC).isoformat()
        revision = int(status.get("status_revision") or 0)
        snapshot = BundleSnapshot(
            project_id=str(project_id),
            saved_at=saved_at,
            status=status,
            context=context,
            reason=reason,
            revision=revision,
        )
        payload = {
            "version": snapshot.version,
            "project_id": snapshot.project_id,
            "saved_at": snapshot.saved_at,
            "reason": snapshot.reason,
            "revision": snapshot.revision,
            "status": snapshot.status,
            "context": snapshot.context,
        }
        checksum = hashlib.sha256(
            json.dumps(payload, default=str, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        payload["checksum"] = checksum
        snapshot.checksum = checksum
        text = json.dumps(payload, default=str, ensure_ascii=False, sort_keys=True, indent=2)
        return payload, text

    @staticmethod
    def _atomic_write(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            # File-level fsync is safe on all platforms.
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        try:
            os.replace(temp_path, path)
        except Exception:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

        # Directory-level fsync ensures the rename is durable on POSIX.
        # os.O_RDONLY is not available on Windows, so we skip this step
        # there -- the file-level fsync above is sufficient for correctness.
        if os.name == "posix":
            directory_fd = None
            try:
                directory_fd = os.open(path.parent, os.O_RDONLY)
                os.fsync(directory_fd)
            except OSError:
                pass
            finally:
                if directory_fd is not None:
                    os.close(directory_fd)

    def save(
        self,
        project_id: UUID,
        *,
        status: dict[str, Any],
        context: dict[str, Any],
        reason: str,
    ) -> Path:
        payload, text = self._serialize_snapshot(
            project_id,
            status=status,
            context=context,
            reason=reason,
        )
        latest = self._latest_path(project_id)
        self._atomic_write(latest, text)

        history_dir = self._history_path(project_id)
        history_dir.mkdir(parents=True, exist_ok=True)
        safe_ts = str(payload["saved_at"]).replace(":", "-")
        history = history_dir / f"bundle_r{int(payload['revision']):06d}_{safe_ts}.json"
        self._atomic_write(history, text)
        return latest

    async def save_async(
        self,
        project_id: UUID,
        *,
        status: dict[str, Any],
        context: dict[str, Any],
        reason: str,
    ) -> Path:
        return await asyncio.to_thread(
            self.save,
            project_id,
            status=status,
            context=context,
            reason=reason,
        )

    @staticmethod
    def _validate_payload(raw: Any) -> dict[str, Any]:
        if not isinstance(raw, dict):
            raise ValueError("Snapshot payload must be a JSON object")

        checksum = str(raw.get("checksum") or "").strip()
        candidate = dict(raw)
        candidate.pop("checksum", None)
        expected_checksum = hashlib.sha256(
            json.dumps(candidate, default=str, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        if checksum and checksum != expected_checksum:
            raise ValueError("Snapshot checksum mismatch")
        return raw

    def _read_snapshot(self, path: Path) -> dict[str, Any]:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return self._validate_payload(raw)

    def _load_history_fallback(self, project_id: UUID) -> dict[str, Any] | None:
        history_dir = self._history_path(project_id)
        if not history_dir.exists():
            return None

        candidates = sorted(history_dir.glob("bundle_*.json"), reverse=True)
        best_payload: dict[str, Any] | None = None
        best_revision = -1
        for candidate in candidates:
            try:
                payload = self._read_snapshot(candidate)
            except Exception:
                continue
            revision = int(payload.get("revision") or 0)
            if revision > best_revision:
                best_revision = revision
                best_payload = payload
        return best_payload

    def load(self, project_id: UUID) -> dict[str, Any] | None:
        latest = self._latest_path(project_id)
        if latest.exists() and latest.is_file():
            try:
                return self._read_snapshot(latest)
            except Exception:
                self.quarantine(project_id, reason="corrupt_latest_snapshot")

        return self._load_history_fallback(project_id)

    def list_all(self) -> list[dict[str, Any]]:
        bundles: list[dict[str, Any]] = []
        projects_dir = self._root / "projects"
        if not projects_dir.exists():
            return bundles

        for project_dir in projects_dir.iterdir():
            if not project_dir.is_dir():
                continue
            try:
                project_id = UUID(project_dir.name)
            except ValueError:
                continue
            loaded = self.load(project_id)
            if loaded is None:
                continue
            loaded["project_id"] = project_dir.name
            bundles.append(loaded)

        bundles.sort(key=lambda item: int(item.get("revision") or 0), reverse=True)
        return bundles

    def quarantine(self, project_id: UUID, *, reason: str) -> Path | None:
        latest = self._latest_path(project_id)
        if not latest.exists() or not latest.is_file():
            return None

        quarantine_dir = self._quarantine_path(project_id)
        quarantine_dir.mkdir(parents=True, exist_ok=True)
        safe_reason = (
            "".join(
                ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in str(reason).strip()
            ).strip("_")
            or "quarantined"
        )
        timestamp = datetime.now(UTC).isoformat().replace(":", "-")
        target = quarantine_dir / f"bundle_{timestamp}_{safe_reason}.json"
        latest.replace(target)
        return target
