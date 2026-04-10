#!/usr/bin/env python3
"""
Image generation script for video-creator projects.
Generates images from prompt files using Google AI (Nano Banana Pro / Imagen 3).

Usage:
    python generate_images.py [--dir PROJECT_DIR] [--dry-run]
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
    """Parse a prompt .md file and extract sections."""
    content = filepath.read_text()

    sections = {}

    # Extract Generation Prompt
    match = re.search(r'## Generation Prompt\s*\n(.*?)(?=\n## |\Z)', content, re.DOTALL)
    if match:
        sections["prompt"] = match.group(1).strip()

    # Extract Negative Prompt
    match = re.search(r'## Negative Prompt\s*\n(.*?)(?=\n## |\Z)', content, re.DOTALL)
    if match:
        sections["negative_prompt"] = match.group(1).strip()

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

    # Extract metadata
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


# Mapping from prompt directory to asset output directory
PROMPT_TO_ASSET_DIR = {
    "01_style_frames": "style_frames",
    "02_characters": "characters",
    "03_locations": "locations",
    "04_props": "props",
    "05_shot_frames": "shot_frames",
}


def collect_prompt_files(project_dir: Path) -> list[tuple[Path, str]]:
    """Collect all image prompt files and their target asset directories."""
    prompts_dir = project_dir / "prompts"
    files = []

    for prompt_subdir, asset_subdir in PROMPT_TO_ASSET_DIR.items():
        subdir = prompts_dir / prompt_subdir
        if subdir.exists():
            for md_file in sorted(subdir.glob("*.md")):
                files.append((md_file, asset_subdir))

    return files


def generate_with_nano_banana(client, prompt: str, aspect_ratio: str = "16:9", resolution: str = "1K"):
    """Generate image using Nano Banana Pro (Gemini 3 Pro Image)."""
    from google.genai import types

    response = client.models.generate_content(
        model="gemini-3-pro-image-preview",
        contents=prompt,
        config=types.GenerateContentConfig(
            image_config=types.ImageConfig(
                aspect_ratio=aspect_ratio,
                image_size=resolution,
            ),
        ),
    )

    for part in response.parts:
        if image := part.as_image():
            return image

    return None


def generate_with_imagen(client, prompt: str, negative_prompt: str = "", aspect_ratio: str = "16:9"):
    """Generate image using Imagen 3 (fallback)."""
    from google.genai import types

    config = types.GenerateImagesConfig(
        number_of_images=1,
        aspect_ratio=aspect_ratio,
        output_mime_type="image/png",
        include_rai_reason=True,
    )

    response = client.models.generate_images(
        model="imagen-3.0-generate-002",
        prompt=prompt,
        config=config,
    )

    if response.generated_images:
        return response.generated_images[0].image

    return None


def generate_image(client, sections: dict, max_retries: int = 3):
    """Generate an image with retry logic and model fallback."""
    prompt = sections.get("prompt", "")
    negative = sections.get("negative_prompt", "")
    params = sections.get("params", {})

    aspect_ratio = params.get("aspect_ratio", "16:9")
    resolution = params.get("resolution", "1K")

    # Append negative prompt to main prompt for Nano Banana Pro
    full_prompt = prompt
    if negative:
        full_prompt += f"\n\nAVOID: {negative}"

    for attempt in range(max_retries):
        try:
            # Try Nano Banana Pro first
            image = generate_with_nano_banana(client, full_prompt, aspect_ratio, resolution)
            if image:
                return image, "nano_banana_pro"
        except Exception as e:
            error_str = str(e).lower()
            if "not found" in error_str or "not available" in error_str:
                # Model not available, try Imagen 3
                break
            if attempt < max_retries - 1:
                wait = 2 ** (attempt + 1)
                print(f"  Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                time.sleep(wait)
                continue
            print(f"  Nano Banana Pro failed after {max_retries} attempts: {e}")
            break

    # Fallback to Imagen 3
    print("  Falling back to Imagen 3...")
    for attempt in range(max_retries):
        try:
            image = generate_with_imagen(client, prompt, negative, aspect_ratio)
            if image:
                return image, "imagen_3"
        except Exception as e:
            if attempt < max_retries - 1:
                wait = 2 ** (attempt + 1)
                print(f"  Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                time.sleep(wait)
                continue
            print(f"  Imagen 3 failed after {max_retries} attempts: {e}")

    return None, None


def main():
    parser = argparse.ArgumentParser(description="Generate images from video-creator prompts")
    parser.add_argument("--dir", type=str, default=".", help="Project directory path")
    parser.add_argument("--dry-run", action="store_true", help="Parse prompts without calling API")
    args = parser.parse_args()

    project_dir = Path(args.dir).resolve()

    if not (project_dir / "prompts").exists():
        print(f"ERROR: No 'prompts/' directory found in {project_dir}")
        sys.exit(1)

    # Collect all prompt files
    prompt_files = collect_prompt_files(project_dir)

    if not prompt_files:
        print("No image prompt files found.")
        return

    print(f"Found {len(prompt_files)} image prompts to process.")

    if args.dry_run:
        print("\n[DRY RUN] Validating prompts...\n")
        for filepath, asset_dir in prompt_files:
            sections = parse_prompt_file(filepath)
            has_prompt = bool(sections.get("prompt"))
            print(f"  {'OK' if has_prompt else 'MISSING PROMPT'}: {filepath.name} -> assets/{asset_dir}/")
            if not has_prompt:
                print(f"    WARNING: No '## Generation Prompt' section found")
        print("\nDry run complete. No API calls made.")
        return

    # Load API key and initialize client
    api_key = load_env(project_dir)

    from google import genai
    client = genai.Client(api_key=api_key)

    # Process each prompt
    success_count = 0
    fail_count = 0

    for i, (filepath, asset_dir) in enumerate(prompt_files):
        print(f"\n[{i + 1}/{len(prompt_files)}] {filepath.name}")

        sections = parse_prompt_file(filepath)
        if not sections.get("prompt"):
            print("  SKIPPED: No generation prompt found")
            fail_count += 1
            continue

        # Generate image
        image, model_used = generate_image(client, sections)

        if image:
            # Save to assets directory
            output_dir = project_dir / "assets" / asset_dir
            output_dir.mkdir(parents=True, exist_ok=True)

            output_name = filepath.stem.replace("_prompt", "").replace("_reference", "").replace("_background", "").replace("_keyframe", "")
            output_path = output_dir / f"{output_name}.png"

            image.save(str(output_path))
            print(f"  SAVED: {output_path.relative_to(project_dir)} (model: {model_used})")
            success_count += 1
        else:
            print("  FAILED: Could not generate image")
            fail_count += 1

        # Rate limiting
        if i < len(prompt_files) - 1:
            time.sleep(6)

    print(f"\nDone. {success_count} succeeded, {fail_count} failed out of {len(prompt_files)} total.")


if __name__ == "__main__":
    main()
