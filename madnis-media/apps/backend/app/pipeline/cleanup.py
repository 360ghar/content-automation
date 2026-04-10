"""Cleanup utilities for rejected and orphaned pipeline assets."""

import logging
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger(__name__)


async def cleanup_rejected_assets(
    project_id: str, asset_ids: list[str], storage_path: str | None = None
) -> int:
    """Delete local files for rejected assets. Returns count of files deleted."""
    base = Path(storage_path or settings.STORAGE_PATH) / "projects" / str(project_id)
    deleted = 0

    for asset_id in asset_ids:
        # Check common asset storage locations
        for subdir in ("assets", "frames", "style_frames", "character_refs", "location_refs"):
            asset_dir = base / subdir
            if not asset_dir.exists():
                continue
            for file in asset_dir.iterdir():
                if asset_id in file.name:
                    try:
                        file.unlink()
                        deleted += 1
                        logger.info("Deleted rejected asset file: %s", file)
                    except OSError as exc:
                        logger.warning("Failed to delete %s: %s", file, exc)

    return deleted


async def cleanup_orphaned_files(
    project_id: str, known_asset_ids: set[str], storage_path: str | None = None
) -> int:
    """Remove files not referenced by any known asset ID."""
    base = Path(storage_path or settings.STORAGE_PATH) / "projects" / str(project_id)
    if not base.exists():
        return 0

    deleted = 0
    for subdir in ("assets", "frames", "style_frames", "character_refs", "location_refs"):
        asset_dir = base / subdir
        if not asset_dir.exists():
            continue
        for file in asset_dir.iterdir():
            if file.is_file() and not any(aid in file.name for aid in known_asset_ids):
                try:
                    file.unlink()
                    deleted += 1
                    logger.info("Deleted orphaned file: %s", file)
                except OSError as exc:
                    logger.warning("Failed to delete orphaned %s: %s", file, exc)

    return deleted
