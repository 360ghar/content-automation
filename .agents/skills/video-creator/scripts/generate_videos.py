#!/usr/bin/env python3
"""
Video generation script for video-creator projects.
Generates video clips from prompt files using Google AI (Veo 3).

Usage:
    python generate_videos.py [--dir PROJECT_DIR] [--dry-run] [--fast]
"""

import argparse
import os
import re
import sys
import time
from pathlib import Path


def load_env(project_dir: Path):
    """Load .env file from project directory."""
    env_file = project_dir / ".env"
    if env_file.exists():
        from dotenv import load_dotenv
        load_dotenv(env_file)

    api_key = os.getenv("GOOGLE_AI_API_KEY")
    if not api_key:
        print("ERROR: GOOGLE_AI_API_KEY not found.")
        print(f"Add it to {env_file} or set as environment variable.")
        sys.exit(1)
    return api_key


def parse_prompt_file(filepath: Path) -> dict:
    """Parse a video prompt .md file and extract sections."""
    content = filepath.read_text()

    sections = {}

    # Extract Generation Prompt
    match = re.search(r'## Generation Prompt\s*\n(.*?)(?=\n## |\Z)', content, re.DOTALL)
    if match:
        sections["prompt"] = match.group(1).strip()

    # Extract Parameters
    match = re.search(r'## Parameters\s*\n(.*?)(?=\n## |\Z)', content, re.DOTALL)
    if match:
        params_text = match.group(1).strip()
        sections["params"] = {}
        for line in params_text.split("\n"):
            line = line.strip().lstrip("- ")
            if ":" in line:
                key, val = line.split(":", 1)
                sections["params"][key.strip().lower().replace(" ", "_")] = val.strip()

    # Extract metadata (for shot_id)
    match = re.search(r'## Metadata\s*\n(.*?)(?=\n## |\Z)', content, re.DOTALL)
    if match:
        meta_text = match.group(1).strip()
        sections["metadata"] = {}
        for line in meta_text.split("\n"):
            line = line.strip().lstrip("- ")
            if ":" in line:
                key, val = line.split(":", 1)
                sections["metadata"][key.strip().lower().replace(" ", "_")] = val.strip()

    return sections


def find_start_frame(project_dir: Path, shot_id: str) -> Path | None:
    """Find start frame image for a shot."""
    frames_dir = project_dir / "assets" / "shot_frames"
    if not frames_dir.exists():
        return None

    # Try common naming patterns
    for pattern in [f"{shot_id}_keyframe.png", f"{shot_id}.png", f"{shot_id}_start.png"]:
        candidate = frames_dir / pattern
        if candidate.exists():
            return candidate

    # Glob for any match
    matches = list(frames_dir.glob(f"{shot_id}*"))
    return matches[0] if matches else None


def generate_video(client, sections: dict, start_frame_path: Path | None, model: str, max_retries: int = 3):
    """Generate a video clip with retry logic."""
    from google.genai import types

    prompt = sections.get("prompt", "")
    params = sections.get("params", {})

    aspect_ratio = params.get("aspect_ratio", "16:9")
    duration_str = params.get("duration", "8")
    try:
        duration = int(float(duration_str))
        duration = max(5, min(8, duration))  # Clamp to 5-8
    except ValueError:
        duration = 8

    config = types.GenerateVideosConfig(
        number_of_videos=1,
        duration_seconds=duration,
        aspect_ratio=aspect_ratio,
        enhance_prompt=True,
        person_generation="allow_adult",
    )

    kwargs = {
        "model": model,
        "prompt": prompt,
        "config": config,
    }

    # Use start frame if available (image-to-video)
    if start_frame_path:
        kwargs["image"] = types.Image.from_file(str(start_frame_path))
        print(f"  Using start frame: {start_frame_path.name}")

    for attempt in range(max_retries):
        try:
            operation = client.models.generate_videos(**kwargs)

            # Poll until complete
            poll_count = 0
            while not operation.done:
                poll_count += 1
                if poll_count % 3 == 0:
                    print(f"  Still generating... ({poll_count * 20}s elapsed)")
                time.sleep(20)
                operation = client.operations.get(operation)

            # Extract video
            if operation.response and operation.response.generated_videos:
                video = operation.response.generated_videos[0]
                client.files.download(file=video.video)
                return video.video

            print("  WARNING: Operation completed but no video returned")
            return None

        except Exception as e:
            if attempt < max_retries - 1:
                wait = 30 * (attempt + 1)
                print(f"  Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                time.sleep(wait)
                continue
            print(f"  FAILED after {max_retries} attempts: {e}")

    return None


def main():
    parser = argparse.ArgumentParser(description="Generate videos from video-creator prompts")
    parser.add_argument("--dir", type=str, default=".", help="Project directory path")
    parser.add_argument("--dry-run", action="store_true", help="Parse prompts without calling API")
    parser.add_argument("--fast", action="store_true", help="Use fast model (lower quality)")
    args = parser.parse_args()

    project_dir = Path(args.dir).resolve()
    video_prompts_dir = project_dir / "prompts" / "06_video"

    if not video_prompts_dir.exists():
        print(f"ERROR: No 'prompts/06_video/' directory found in {project_dir}")
        sys.exit(1)

    model = "veo-3.0-fast-generate-001" if args.fast else "veo-3.1-generate-preview"

    # Collect prompt files
    prompt_files = sorted(video_prompts_dir.glob("*.md"))

    if not prompt_files:
        print("No video prompt files found.")
        return

    print(f"Found {len(prompt_files)} video prompts to process.")
    print(f"Model: {model}")

    if args.dry_run:
        print("\n[DRY RUN] Validating prompts...\n")
        for filepath in prompt_files:
            sections = parse_prompt_file(filepath)
            has_prompt = bool(sections.get("prompt"))
            shot_id = sections.get("metadata", {}).get("shot_id", "unknown")
            start_frame = find_start_frame(project_dir, shot_id)
            print(f"  {'OK' if has_prompt else 'MISSING'}: {filepath.name}")
            print(f"    Shot: {shot_id} | Start frame: {'YES' if start_frame else 'NO'}")
        print("\nDry run complete. No API calls made.")
        return

    # Load API key and initialize client
    api_key = load_env(project_dir)

    from google import genai
    client = genai.Client(api_key=api_key)

    # Ensure output directory exists
    output_dir = project_dir / "video"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Process each prompt
    success_count = 0
    fail_count = 0

    for i, filepath in enumerate(prompt_files):
        print(f"\n[{i + 1}/{len(prompt_files)}] {filepath.name}")

        sections = parse_prompt_file(filepath)
        if not sections.get("prompt"):
            print("  SKIPPED: No generation prompt found")
            fail_count += 1
            continue

        shot_id = sections.get("metadata", {}).get("shot_id", filepath.stem.replace("_video", ""))
        start_frame = find_start_frame(project_dir, shot_id)

        video = generate_video(client, sections, start_frame, model)

        if video:
            output_path = output_dir / f"{shot_id}.mp4"
            video.save(str(output_path))
            print(f"  SAVED: {output_path.relative_to(project_dir)}")
            success_count += 1
        else:
            print(f"  FAILED: Could not generate video for {shot_id}")
            fail_count += 1

    print(f"\nDone. {success_count} succeeded, {fail_count} failed out of {len(prompt_files)} total.")


if __name__ == "__main__":
    main()
