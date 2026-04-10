from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse


@dataclass(frozen=True)
class AssemblyOutputExport:
    export_key: str
    source_ref: str
    archive_path: str


@dataclass(frozen=True)
class RuntimeLogExport:
    log_key: str
    archive_path: str
    payload: Any


@dataclass(frozen=True)
class ProjectExportSnapshot:
    assembly_outputs: list[AssemblyOutputExport]
    runtime_logs: list[RuntimeLogExport]


def _file_url_to_path(url: str) -> str:
    """Convert a file:// URL to a local filesystem path.

    Handles file:///path (3 slashes on Unix), file://host/path (2 slashes),
    and bare file:/path (1 slash) correctly.
    """
    if not url.startswith("file:"):
        return url
    parsed = urlparse(url)
    # urlparse produces netloc="" for file:///path and netloc="host" for
    # file://host/path.  On Unix the leading slash is part of the path.
    path = unquote(parsed.path)
    if parsed.netloc:
        # file://host/path -> /path (host portion ignored for local files)
        return f"/{path.lstrip('/')}" if not path.startswith("/") else path
    return path


def build_export_manifest(
    project: dict[str, Any],
    *,
    exported_at: datetime | None = None,
) -> dict[str, Any]:
    timestamp = exported_at or datetime.now(UTC)
    return {
        "project_id": str(project.get("id")),
        "project_name": project.get("name") or project.get("title", "Untitled"),
        "exported_at": timestamp.isoformat(),
        "items": [],
    }


def build_project_export_snapshot(pipeline_context: dict[str, Any]) -> ProjectExportSnapshot:
    assembly_outputs: list[AssemblyOutputExport] = []
    runtime_logs: list[RuntimeLogExport] = []

    for export_key in ("assembled_video", "color_graded_video", "final_export"):
        export_data = pipeline_context.get(export_key)
        if not isinstance(export_data, dict):
            continue
        source_ref = str(export_data.get("storage_path") or export_data.get("url") or "").strip()
        if not source_ref:
            continue
        suffix = Path(_file_url_to_path(source_ref)).suffix or ".mp4"
        assembly_outputs.append(
            AssemblyOutputExport(
                export_key=export_key,
                source_ref=source_ref,
                archive_path=f"exports/{export_key}{suffix}",
            )
        )

    for log_key in (
        "live_generations",
        "artifacts",
        "audit_log",
        "prompt_versions",
        "generation_attempts",
    ):
        payload = pipeline_context.get(log_key)
        if payload in (None, {}, []):
            continue
        runtime_logs.append(
            RuntimeLogExport(
                log_key=log_key,
                archive_path=f"logs/{log_key}.json",
                payload=payload,
            )
        )

    return ProjectExportSnapshot(
        assembly_outputs=assembly_outputs,
        runtime_logs=runtime_logs,
    )
