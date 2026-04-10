"""Project export service for creating downloadable zip archives."""

import asyncio
import json
import logging
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

import httpx

from app.services.export_snapshot import (
    ProjectExportSnapshot,
    build_export_manifest,
    build_project_export_snapshot,
)
from app.utils.storage import resolve_storage_root

logger = logging.getLogger(__name__)

README_TEMPLATE = """# Project Export: {project_name}

Generated: {timestamp}

## Folder Structure

- `creative_brief.json` - The original creative brief
- `master_script.json` - The complete master script with all shots
- `style_guide.json` - Visual style guide for the project

- `prompts/` - All generation prompts organized by pipeline phase
  - `01_script_generation/` - Structure and shot expansion prompts
  - `02_asset_generation/` - Character, location, prop, style frame prompts
  - `03_shot_prompts/` - Complete shot generation prompts
  - `04_frame_generation/` - Frame image generation prompts
  - `05_video_generation/` - Animation prompts for video clips
  - `06_audio/` - Dialogue, music, and SFX prompts
  - `07_assembly/` - Final assembly and color grading configs

- `assets/` - Generated images organized by type
  - `characters/` - Character reference images
  - `locations/` - Background/location images
  - `props/` - Prop images
  - `style_frames/` - Style guide frames
  - `start_frames/` - Start frames for video generation

- `shots/` - Per-shot content
  - `shot_XX/` - Each shot folder contains:
    - `shot_definition.json` - Full shot definition
    - `shot_prompt.txt` - Complete shot prompt
    - `frame_prompt.txt` - Prompt for frame generation
    - `animation_prompt.txt` - Prompt for video animation
    - `start_frame.png` - The start frame image
    - `frame.png` - The generated frame image
    - `video.mp4` - The generated video clip (if available)
    - `qc_history.json` - QC evaluation history

- `audio/` - Audio files
  - `dialogue/` - TTS dialogue files
  - `music/` - Background music
  - `sfx/` - Sound effects

- `qc_reports/` - Quality control reports
  - `assets_qc.json` - All asset QC iterations
  - `frames_qc.json` - Frame QC iterations
  - `videos_qc.json` - Video QC iterations

## How to Use These Files

### To regenerate or modify assets:
1. Open the prompt.txt file for the asset you want to modify
2. Use the prompt with an image generation AI (e.g., Midjourney, DALL-E, Stable Diffusion)
3. Reference the existing image in the same folder as a style guide

### To generate shot videos:
1. Use the shot's `animation_prompt.txt` with the `start_frame.png` as reference
2. Feed both into a video generation tool (e.g., Runway, Pika, Kling)
3. The prompt describes the motion and camera work to apply

### To assemble the final video:
1. Collect all shot videos from `shots/*/video.mp4`
2. Order by shot number (shot_01, shot_02, etc.)
3. Use video editing software (DaVinci Resolve, Premiere, FFmpeg) to combine
4. Add audio from the audio folder

## Notes
- Missing files are logged in `export_manifest.json`
- Each prompt includes the context needed to regenerate or iterate
- QC history shows all iterations and feedback for quality improvements
"""

# Phase name mapping for folder organization
PHASE_FOLDER_MAP = {
    "script_generation": "01_script_generation",
    "asset_generation": "02_asset_generation",
    "shot_prompt_building": "03_shot_prompts",
    "frame_generation": "04_frame_generation",
    "video_generation": "05_video_generation",
    "audio_production": "06_audio",
    "assembly": "07_assembly",
}


class ProjectExportService:
    """Service for exporting project assets as a downloadable zip file."""

    def __init__(self) -> None:
        self.http_client = httpx.AsyncClient(timeout=60.0)

    async def close(self) -> None:
        """Close the HTTP client."""
        await self.http_client.aclose()

    async def _write_zip_entry(self, zf: ZipFile, path: str, content: str | bytes) -> None:
        """Write compressed zip members without blocking the event loop."""
        await asyncio.to_thread(zf.writestr, path, content)

    def _sanitize_filename(self, name: str) -> str:
        """Sanitize a string for use as a filename."""
        sanitized = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name)
        return sanitized.lower()[:50]

    def _resolve_file_url(self, file_url: str | None) -> str | None:
        """Resolve a persisted file reference to a safe local storage path."""
        if not file_url:
            return None

        if file_url.startswith("http://") or file_url.startswith("https://"):
            logger.warning("Blocked remote export source", extra={"file_url": file_url})
            return None

        storage_root = resolve_storage_root()
        if file_url.startswith("file://"):
            candidate = Path(file_url.removeprefix("file://"))
        else:
            raw_path = Path(file_url)
            candidate = raw_path if raw_path.is_absolute() else storage_root / file_url.lstrip("/")

        try:
            resolved = candidate.resolve()
            resolved.relative_to(storage_root)
        except Exception:
            logger.warning("Blocked unsafe export source", extra={"file_url": file_url})
            return None

        return str(resolved)

    async def _fetch_file(self, url: str) -> bytes | None:
        """Fetch a file from a URL and return its contents."""
        try:
            target = Path(url)
            if not target.exists() or not target.is_file():
                logger.warning(f"Missing export source file {url}")
                return None
            return await asyncio.to_thread(target.read_bytes)
        except Exception as e:
            logger.warning(f"Error reading export source {url}: {e}")
        return None

    async def export_project(
        self,
        project: dict[str, Any],
        assets: list[dict[str, Any]],
        shots: list[dict[str, Any]],
        characters: list[dict[str, Any]],
        locations: list[dict[str, Any]],
        props: list[dict[str, Any]],
        pipeline_prompts: list[dict[str, Any]] | None = None,
        pipeline_context: dict[str, Any] | None = None,
    ) -> str:
        """
        Create a zip file containing all project assets.

        Args:
            project: Project data dictionary
            assets: List of asset dictionaries
            shots: List of shot dictionaries
            characters: List of character dictionaries
            locations: List of location dictionaries
            props: List of prop dictionaries
            pipeline_prompts: List of pipeline prompt dictionaries from pipeline_prompts table

        Returns:
            Path to the temporary zip file (caller must clean up).
        """
        manifest = build_export_manifest(project)
        export_snapshot = (
            build_project_export_snapshot(pipeline_context)
            if pipeline_context
            else ProjectExportSnapshot(assembly_outputs=[], runtime_logs=[])
        )

        tmp_fd, tmp_path = tempfile.mkstemp(suffix=".zip", prefix="export_")

        with ZipFile(tmp_path, "w", ZIP_DEFLATED) as zf:
            # Add README
            readme_content = README_TEMPLATE.format(
                project_name=project.get("name") or project.get("title", "Untitled"),
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
            )
            await self._write_zip_entry(zf, "README.md", readme_content)

            # Export core project data
            await self._export_creative_brief(zf, project, manifest)
            await self._export_master_script(zf, project, manifest)
            await self._export_style_guide(zf, project, manifest)

            # Export pipeline prompts
            if pipeline_prompts:
                await self._export_pipeline_prompts(zf, pipeline_prompts, manifest)

            # Export assets with full prompts and QC history
            await self._export_assets(zf, assets, characters, locations, props, manifest)

            # Export shots with all prompts
            await self._export_shots(zf, shots, assets, manifest)

            # Export assembly-stage outputs and persisted runtime metadata
            if pipeline_context:
                await self._export_assembly_outputs(zf, export_snapshot, manifest)
                await self._export_runtime_logs(zf, export_snapshot, manifest)

            # Export QC reports
            await self._export_qc_reports(zf, assets, shots, manifest)

            # Add manifest
            await self._write_zip_entry(zf, "export_manifest.json", json.dumps(manifest, indent=2))

        import os
        os.close(tmp_fd)
        return tmp_path

    async def _export_creative_brief(
        self,
        zf: ZipFile,
        project: dict[str, Any],
        manifest: dict[str, Any],
    ) -> None:
        """Export the creative brief JSON."""
        creative_brief = project.get("creative_brief")
        if creative_brief:
            if isinstance(creative_brief, str):
                creative_brief = {"raw": creative_brief}
            await self._write_zip_entry(
                zf, "creative_brief.json", json.dumps(creative_brief, indent=2)
            )
            manifest["items"].append(
                {"path": "creative_brief.json", "status": "included", "type": "config"}
            )

    async def _export_master_script(
        self,
        zf: ZipFile,
        project: dict[str, Any],
        manifest: dict[str, Any],
    ) -> None:
        """Export the master script JSON."""
        master_script = project.get("master_script")
        if master_script:
            if isinstance(master_script, str):
                master_script = {"raw": master_script}
            await self._write_zip_entry(
                zf, "master_script.json", json.dumps(master_script, indent=2)
            )
            manifest["items"].append(
                {"path": "master_script.json", "status": "included", "type": "config"}
            )

    async def _export_style_guide(
        self,
        zf: ZipFile,
        project: dict[str, Any],
        manifest: dict[str, Any],
    ) -> None:
        """Export the style guide JSON."""
        style_guide = project.get("style_guide")
        if style_guide:
            if isinstance(style_guide, str):
                style_guide = {"raw": style_guide}
            await self._write_zip_entry(zf, "style_guide.json", json.dumps(style_guide, indent=2))
            manifest["items"].append(
                {"path": "style_guide.json", "status": "included", "type": "config"}
            )

    async def _export_pipeline_prompts(
        self,
        zf: ZipFile,
        pipeline_prompts: list[dict[str, Any]],
        manifest: dict[str, Any],
    ) -> None:
        """Export all prompts from the pipeline_prompts table organized by phase."""
        # Group prompts by phase
        prompts_by_phase: dict[str, list[dict[str, Any]]] = {}
        for prompt in pipeline_prompts:
            phase = prompt.get("phase", "unknown")
            if phase not in prompts_by_phase:
                prompts_by_phase[phase] = []
            prompts_by_phase[phase].append(prompt)

        # Export each phase
        for phase, prompts in prompts_by_phase.items():
            phase_folder = PHASE_FOLDER_MAP.get(phase, f"unknown/{phase}")

            # Group by prompt type within phase
            prompts_by_type: dict[str, list[dict[str, Any]]] = {}
            for prompt in prompts:
                prompt_type = prompt.get("prompt_type", "general")
                if prompt_type not in prompts_by_type:
                    prompts_by_type[prompt_type] = []
                prompts_by_type[prompt_type].append(prompt)

            for prompt_type, type_prompts in prompts_by_type.items():
                # Create folder for type
                type_folder = f"prompts/{phase_folder}/{prompt_type}"

                for idx, prompt_data in enumerate(type_prompts, 1):
                    entity_id = prompt_data.get("entity_id", "")
                    entity_type = prompt_data.get("entity_type", "")

                    # Create descriptive filename
                    if entity_id and entity_type:
                        filename = f"{entity_type}_{entity_id[:8]}"
                    else:
                        filename = f"{prompt_type}_{str(idx).zfill(3)}"

                    prompt_path = f"{type_folder}/{filename}.txt"

                    # Write prompt with metadata
                    content = prompt_data.get("prompt_text", "")
                    metadata = prompt_data.get("metadata", {})
                    if metadata:
                        content = f"# Metadata\n# {json.dumps(metadata)}\n\n{content}"

                    await self._write_zip_entry(zf, prompt_path, content)
                    manifest["items"].append(
                        {
                            "path": prompt_path,
                            "status": "included",
                            "type": "prompt",
                            "phase": phase,
                            "prompt_type": prompt_type,
                        }
                    )

    async def _export_assets(
        self,
        zf: ZipFile,
        assets: list[dict[str, Any]],
        characters: list[dict[str, Any]],
        locations: list[dict[str, Any]],
        props: list[dict[str, Any]],
        manifest: dict[str, Any],
    ) -> None:
        """Export assets including prompts, images, and QC history."""
        # Create lookup maps
        character_map = {c.get("character_id") or c.get("id"): c for c in characters}
        location_map = {
            location.get("location_id") or location.get("id"): location for location in locations
        }
        prop_map = {p.get("prop_id") or p.get("id"): p for p in props}

        for asset in assets:
            try:
                asset_type = asset.get("asset_type", "unknown")
                asset_id = str(asset.get("id", "unknown"))[:8]

                # Determine folder based on asset type
                if asset_type in ("character_reference", "character_ref"):
                    type_folder = "characters"
                    char_id = (asset.get("metadata") or {}).get("character_id")
                    name = (
                        character_map.get(char_id, {}).get("name", "character")
                        if char_id
                        else "character"
                    )
                elif asset_type in ("location_background", "location_ref"):
                    type_folder = "locations"
                    loc_id = (asset.get("metadata") or {}).get("location_id")
                    name = (
                        location_map.get(loc_id, {}).get("name", "location")
                        if loc_id
                        else "location"
                    )
                elif asset_type == "prop_reference":
                    type_folder = "props"
                    prop_id = (asset.get("metadata") or {}).get("prop_id")
                    name = prop_map.get(prop_id, {}).get("name", "prop") if prop_id else "prop"
                elif asset_type == "style_frame":
                    type_folder = "style_frames"
                    name = "style_frame"
                elif asset_type == "start_frame":
                    type_folder = "start_frames"
                    name = "start_frame"
                elif asset_type in (
                    "dialogue",
                    "music",
                    "sfx",
                    "audio_dialogue",
                    "audio_music",
                    "audio_sfx",
                ):
                    normalized_audio_type = asset_type.removeprefix("audio_")
                    type_folder = f"audio/{normalized_audio_type}"
                    name = normalized_audio_type
                else:
                    type_folder = "other"
                    name = "asset"

                sanitized_name = self._sanitize_filename(name)
                base_filename = f"{sanitized_name}_{asset_id}"

                # Save generation prompt (prefer full_generation_prompt over generation_prompt)
                prompt = (
                    asset.get("full_generation_prompt")
                    or asset.get("generation_prompt")
                    or (asset.get("metadata") or {}).get("prompt")
                )
                if prompt:
                    prompt_path = f"prompts/assets/{type_folder}/{base_filename}.txt"
                    await self._write_zip_entry(zf, prompt_path, prompt)
                    manifest["items"].append(
                        {"path": prompt_path, "status": "included", "type": "prompt"}
                    )

                # Save QC history for this asset
                qc_history = asset.get("qc_history")
                if qc_history:
                    qc_path = f"qc_reports/assets/{base_filename}_qc.json"
                    await self._write_zip_entry(zf, qc_path, json.dumps(qc_history, indent=2))
                    manifest["items"].append(
                        {"path": qc_path, "status": "included", "type": "qc_report"}
                    )

                # Save image/audio file
                raw_file_ref = asset.get("file_url")
                file_url = self._resolve_file_url(raw_file_ref)
                if raw_file_ref and not file_url:
                    manifest["items"].append(
                        {
                            "path": f"assets/{type_folder}/{base_filename}.bin",
                            "status": "skipped",
                            "reason": "unsafe_source_ref",
                            "type": "media",
                        }
                    )
                    continue
                if file_url:
                    file_data = await self._fetch_file(file_url)
                    if file_data:
                        # Determine extension
                        url_lower = file_url.lower()
                        if asset_type in (
                            "dialogue",
                            "music",
                            "sfx",
                            "audio_dialogue",
                            "audio_music",
                            "audio_sfx",
                        ):
                            ext = "mp3" if "mp3" in url_lower else "wav"
                            file_path = f"{type_folder}/{base_filename}.{ext}"
                        elif "png" in url_lower:
                            ext = "png"
                            file_path = f"assets/{type_folder}/{base_filename}.{ext}"
                        elif "mp4" in url_lower:
                            ext = "mp4"
                            file_path = f"assets/{type_folder}/{base_filename}.{ext}"
                        else:
                            ext = "jpg"
                            file_path = f"assets/{type_folder}/{base_filename}.{ext}"

                        await self._write_zip_entry(zf, file_path, file_data)
                        manifest["items"].append(
                            {"path": file_path, "status": "included", "type": "media"}
                        )
                    else:
                        manifest["items"].append(
                            {
                                "path": f"assets/{type_folder}/{base_filename}.png",
                                "status": "missing",
                                "reason": "fetch_failed",
                                "type": "media",
                            }
                        )
            except Exception as e:
                logger.warning(f"Failed to export asset: {e}")
                manifest["items"].append(
                    {
                        "path": f"assets/unknown/{asset.get('id', 'unknown')}",
                        "status": "error",
                        "reason": str(e),
                        "type": "asset",
                    }
                )

    async def _export_shots(
        self,
        zf: ZipFile,
        shots: list[dict[str, Any]],
        assets: list[dict[str, Any]],
        manifest: dict[str, Any],
    ) -> None:
        """Export shots including all prompts, frames, and videos."""
        # Create asset lookup by ID
        asset_map = {str(a.get("id")): a for a in assets}
        start_frame_by_shot = {
            str(a.get("metadata", {}).get("shot_id") or ""): a
            for a in assets
            if a.get("asset_type") == "start_frame"
        }
        video_by_shot = {
            str(a.get("metadata", {}).get("shot_id") or ""): a
            for a in assets
            if a.get("asset_type") in {"video_clip", "video"}
        }

        for idx, shot in enumerate(shots, 1):
            try:
                shot_num = str(idx).zfill(2)
                shot_folder = f"shots/shot_{shot_num}"

                # Extract shot data
                shot_data = shot.get("shot", {}) or {}
                action_desc = shot_data.get("action_description") or shot.get(
                    "action_description", ""
                )
                camera_movement = shot_data.get("camera_movement") or shot.get(
                    "camera_movement", ""
                )
                shot_type = shot_data.get("shot_type") or shot.get("shot_type", "")
                dialogue = shot_data.get("dialogue") or shot.get("dialogue", []) or []
                emotional_beat = shot_data.get("emotional_beat") or shot.get("emotional_beat", "")
                duration = shot_data.get("duration") or shot.get("duration")

                # Save shot definition
                shot_definition = {
                    "shot_number": idx,
                    "shot_type": shot_type,
                    "action_description": action_desc,
                    "camera_movement": camera_movement,
                    "dialogue": dialogue,
                    "emotional_beat": emotional_beat,
                    "duration": duration,
                }
                # Remove None values
                shot_definition = {k: v for k, v in shot_definition.items() if v}
                await self._write_zip_entry(
                    zf,
                    f"{shot_folder}/shot_definition.json",
                    json.dumps(shot_definition, indent=2),
                )
                manifest["items"].append(
                    {
                        "path": f"{shot_folder}/shot_definition.json",
                        "status": "included",
                        "type": "config",
                    }
                )

                # Save shot prompt (complete prompt built for shot generation)
                shot_prompt = shot.get("shot_prompt")
                if shot_prompt:
                    await self._write_zip_entry(zf, f"{shot_folder}/shot_prompt.txt", shot_prompt)
                    manifest["items"].append(
                        {
                            "path": f"{shot_folder}/shot_prompt.txt",
                            "status": "included",
                            "type": "prompt",
                        }
                    )

                # Save frame generation prompt
                frame_prompt = shot.get("frame_generation_prompt")
                if frame_prompt:
                    await self._write_zip_entry(zf, f"{shot_folder}/frame_prompt.txt", frame_prompt)
                    manifest["items"].append(
                        {
                            "path": f"{shot_folder}/frame_prompt.txt",
                            "status": "included",
                            "type": "prompt",
                        }
                    )

                # Save animation prompt
                animation_prompt = shot.get("animation_prompt")
                if animation_prompt:
                    await self._write_zip_entry(
                        zf, f"{shot_folder}/animation_prompt.txt", animation_prompt
                    )
                    manifest["items"].append(
                        {
                            "path": f"{shot_folder}/animation_prompt.txt",
                            "status": "included",
                            "type": "prompt",
                        }
                    )

                # Save legacy combined prompt (from shot definition)
                prompt_parts = []
                if shot_type:
                    prompt_parts.append(f"Shot Type: {shot_type}")
                if action_desc:
                    prompt_parts.append(f"Action: {action_desc}")
                if camera_movement:
                    prompt_parts.append(f"Camera: {camera_movement}")
                if dialogue:
                    dialogue_text = "\n".join(
                        f"  - {d}" if isinstance(d, str) else f"  - {d.get('text', str(d))}"
                        for d in dialogue
                    )
                    prompt_parts.append(f"Dialogue:\n{dialogue_text}")
                if emotional_beat:
                    prompt_parts.append(f"Emotional Beat: {emotional_beat}")
                if prompt_parts:
                    await self._write_zip_entry(
                        zf, f"{shot_folder}/prompt.txt", "\n\n".join(prompt_parts)
                    )
                    manifest["items"].append(
                        {
                            "path": f"{shot_folder}/prompt.txt",
                            "status": "included",
                            "type": "prompt",
                        }
                    )

                # Save start frame image (from start_frame_id reference)
                start_frame_id = shot.get("start_frame_id")
                if start_frame_id:
                    start_frame_asset = asset_map.get(str(start_frame_id))
                    if not start_frame_asset:
                        start_frame_asset = start_frame_by_shot.get(str(shot.get("shot_id") or ""))
                    if start_frame_asset:
                        raw_start_frame_ref = start_frame_asset.get("file_url")
                        start_frame_url = self._resolve_file_url(raw_start_frame_ref)
                        if raw_start_frame_ref and not start_frame_url:
                            manifest["items"].append(
                                {
                                    "path": f"{shot_folder}/start_frame.png",
                                    "status": "skipped",
                                    "reason": "unsafe_source_ref",
                                    "type": "start_frame",
                                }
                            )
                            start_frame_url = None
                        if start_frame_url:
                            start_frame_data = await self._fetch_file(start_frame_url)
                            if start_frame_data:
                                ext = "png" if "png" in start_frame_url.lower() else "jpg"
                                start_frame_path = f"{shot_folder}/start_frame.{ext}"
                                await self._write_zip_entry(zf, start_frame_path, start_frame_data)
                                manifest["items"].append(
                                    {
                                        "path": start_frame_path,
                                        "status": "included",
                                        "type": "start_frame",
                                    }
                                )

                # Save frame image (thumbnail)
                raw_frame_ref = shot.get("thumbnail_url")
                frame_url = self._resolve_file_url(raw_frame_ref)
                if raw_frame_ref and not frame_url:
                    manifest["items"].append(
                        {
                            "path": f"{shot_folder}/frame.png",
                            "status": "skipped",
                            "reason": "unsafe_source_ref",
                            "type": "frame",
                        }
                    )
                    frame_url = None
                if frame_url:
                    frame_data = await self._fetch_file(frame_url)
                    if frame_data:
                        ext = "png" if "png" in frame_url.lower() else "jpg"
                        frame_path = f"{shot_folder}/frame.{ext}"
                        await self._write_zip_entry(zf, frame_path, frame_data)
                        manifest["items"].append(
                            {"path": frame_path, "status": "included", "type": "frame"}
                        )

                # Save video clip (from video_clip_id reference or file_url)
                video_clip_id = shot.get("video_clip_id")
                video_url = None
                video_source_ref = None
                if video_clip_id:
                    video_asset = asset_map.get(str(video_clip_id))
                    if not video_asset:
                        video_asset = video_by_shot.get(str(shot.get("shot_id") or ""))
                    if video_asset:
                        video_source_ref = video_asset.get("file_url")
                        video_url = self._resolve_file_url(video_source_ref)
                if not video_url:
                    video_source_ref = shot.get("file_url")
                    video_url = self._resolve_file_url(video_source_ref)

                if video_source_ref and not video_url:
                    manifest["items"].append(
                        {
                            "path": f"{shot_folder}/video.mp4",
                            "status": "skipped",
                            "reason": "unsafe_source_ref",
                            "type": "video",
                        }
                    )
                    video_source_ref = None

                if video_url:
                    video_data = await self._fetch_file(video_url)
                    if video_data:
                        video_path = f"{shot_folder}/video.mp4"
                        await self._write_zip_entry(zf, video_path, video_data)
                        manifest["items"].append(
                            {"path": video_path, "status": "included", "type": "video"}
                        )

                # Save QC history if available
                qc_history = shot.get("qc_history")
                if qc_history:
                    qc_path = f"{shot_folder}/qc_history.json"
                    await self._write_zip_entry(zf, qc_path, json.dumps(qc_history, indent=2))
                    manifest["items"].append(
                        {"path": qc_path, "status": "included", "type": "qc_report"}
                    )

            except Exception as e:
                logger.warning(f"Failed to export shot {idx}: {e}")
                manifest["items"].append(
                    {
                        "path": f"shots/shot_{str(idx).zfill(2)}",
                        "status": "error",
                        "reason": str(e),
                        "type": "shot",
                    }
                )

    async def _export_assembly_outputs(
        self,
        zf: ZipFile,
        export_snapshot: ProjectExportSnapshot,
        manifest: dict[str, Any],
    ) -> None:
        for assembly_output in export_snapshot.assembly_outputs:
            file_url = self._resolve_file_url(assembly_output.source_ref)
            if not file_url:
                manifest["items"].append(
                    {
                        "path": assembly_output.archive_path,
                        "status": "skipped",
                        "reason": "unsafe_source_ref",
                        "type": "media",
                    }
                )
                continue

            file_data = await self._fetch_file(file_url)
            if not file_data:
                manifest["items"].append(
                    {
                        "path": assembly_output.archive_path,
                        "status": "missing",
                        "reason": "fetch_failed",
                        "type": "media",
                    }
                )
                continue

            await self._write_zip_entry(zf, assembly_output.archive_path, file_data)
            manifest["items"].append(
                {
                    "path": assembly_output.archive_path,
                    "status": "included",
                    "type": "media",
                }
            )

    async def _export_runtime_logs(
        self,
        zf: ZipFile,
        export_snapshot: ProjectExportSnapshot,
        manifest: dict[str, Any],
    ) -> None:
        for runtime_log in export_snapshot.runtime_logs:
            await self._write_zip_entry(
                zf,
                runtime_log.archive_path,
                json.dumps(runtime_log.payload, indent=2),
            )
            manifest["items"].append(
                {
                    "path": runtime_log.archive_path,
                    "status": "included",
                    "type": "log",
                }
            )

    async def _export_qc_reports(
        self,
        zf: ZipFile,
        assets: list[dict[str, Any]],
        shots: list[dict[str, Any]],
        manifest: dict[str, Any],
    ) -> None:
        """Export consolidated QC reports."""
        # Assets QC
        assets_qc = []
        for asset in assets:
            qc_history = asset.get("qc_history")
            if qc_history:
                assets_qc.append(
                    {
                        "asset_id": str(asset.get("id")),
                        "asset_type": asset.get("asset_type"),
                        "qc_history": qc_history,
                    }
                )
        if assets_qc:
            await self._write_zip_entry(
                zf, "qc_reports/assets_qc.json", json.dumps(assets_qc, indent=2)
            )
            manifest["items"].append(
                {"path": "qc_reports/assets_qc.json", "status": "included", "type": "qc_report"}
            )

        # Frames QC (from shots)
        frames_qc = []
        for idx, shot in enumerate(shots, 1):
            qc_history = shot.get("qc_history")
            if qc_history:
                frames_qc.append(
                    {
                        "shot_number": idx,
                        "shot_id": str(shot.get("id")),
                        "qc_history": qc_history,
                    }
                )
        if frames_qc:
            await self._write_zip_entry(
                zf, "qc_reports/frames_qc.json", json.dumps(frames_qc, indent=2)
            )
            manifest["items"].append(
                {"path": "qc_reports/frames_qc.json", "status": "included", "type": "qc_report"}
            )

        # Videos QC (from video assets)
        videos_qc = []
        for asset in assets:
            if asset.get("asset_type") in ("video", "video_clip"):
                qc_history = asset.get("qc_history")
                if qc_history:
                    videos_qc.append(
                        {
                            "asset_id": str(asset.get("id")),
                            "qc_history": qc_history,
                        }
                    )
        if videos_qc:
            await self._write_zip_entry(
                zf, "qc_reports/videos_qc.json", json.dumps(videos_qc, indent=2)
            )
            manifest["items"].append(
                {"path": "qc_reports/videos_qc.json", "status": "included", "type": "qc_report"}
            )


# Singleton instance
_export_service: ProjectExportService | None = None


def get_export_service() -> ProjectExportService:
    """Get the export service singleton."""
    global _export_service
    if _export_service is None:
        _export_service = ProjectExportService()
    return _export_service
