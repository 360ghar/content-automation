#!/usr/bin/env python3
"""
Audio generation script for video-creator projects.
Generates dialogue (TTS), music (Lyria 3), and SFX from prompt files.

Usage:
    python generate_audio.py [--dir PROJECT_DIR] [--dry-run] [--type dialogue|music|sfx|all]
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
    """Parse an audio prompt .md file and extract sections."""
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

    # Extract Metadata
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


def generate_dialogue(client, sections: dict, output_path: Path, max_retries: int = 3):
    """Generate dialogue audio using Gemini TTS."""
    from google.genai import types

    prompt = sections.get("prompt", "")
    params = sections.get("params", {})

    voice = params.get("voice", "Kore")

    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"Speak the following dialogue line with appropriate emotion and delivery: {prompt}",
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                voice_name=voice,
                            )
                        )
                    ),
                ),
            )

            for part in response.parts:
                if part.inline_data and part.inline_data.mime_type.startswith("audio"):
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(output_path, "wb") as f:
                        f.write(part.inline_data.data)
                    return True

            print("  WARNING: No audio in response")
            return False

        except Exception as e:
            if attempt < max_retries - 1:
                wait = 2 ** (attempt + 1)
                print(f"  Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                time.sleep(wait)
                continue
            print(f"  FAILED: {e}")

    return False


def generate_music(client, sections: dict, output_path: Path, max_retries: int = 3):
    """Generate music using Lyria 3."""
    from google.genai import types

    prompt = sections.get("prompt", "")
    params = sections.get("params", {})

    duration_str = params.get("duration", "30")
    try:
        duration = int(float(duration_str))
    except ValueError:
        duration = 30

    for attempt in range(max_retries):
        try:
            operation = client.models.generate_music(
                model="lyria-3-clip-preview",
                prompt=prompt,
                config=types.GenerateMusicConfig(
                    duration_seconds=duration,
                ),
            )

            # Poll until complete
            poll_count = 0
            while not operation.done:
                poll_count += 1
                if poll_count % 3 == 0:
                    print(f"  Still generating... ({poll_count * 10}s elapsed)")
                time.sleep(10)
                operation = client.operations.get(operation)

            if operation.response and operation.response.generated_audios:
                audio = operation.response.generated_audios[0]
                output_path.parent.mkdir(parents=True, exist_ok=True)
                audio.save(str(output_path))
                return True

            print("  WARNING: No audio in response")
            return False

        except Exception as e:
            if attempt < max_retries - 1:
                wait = 10 * (attempt + 1)
                print(f"  Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                time.sleep(wait)
                continue
            print(f"  FAILED: {e}")

    return False


def generate_sfx(client, sections: dict, output_path: Path, max_retries: int = 3):
    """Generate sound effects using Lyria 3."""
    # SFX uses the same Lyria model but with shorter durations
    from google.genai import types

    prompt = sections.get("prompt", "")
    params = sections.get("params", {})

    duration_str = params.get("duration", "5")
    try:
        duration = int(float(duration_str))
        duration = min(duration, 30)
    except ValueError:
        duration = 5

    for attempt in range(max_retries):
        try:
            operation = client.models.generate_music(
                model="lyria-3-clip-preview",
                prompt=f"Sound effect: {prompt}",
                config=types.GenerateMusicConfig(
                    duration_seconds=duration,
                ),
            )

            while not operation.done:
                time.sleep(10)
                operation = client.operations.get(operation)

            if operation.response and operation.response.generated_audios:
                audio = operation.response.generated_audios[0]
                output_path.parent.mkdir(parents=True, exist_ok=True)
                audio.save(str(output_path))
                return True

            return False

        except Exception as e:
            if attempt < max_retries - 1:
                wait = 10 * (attempt + 1)
                print(f"  Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                time.sleep(wait)
                continue
            print(f"  FAILED: {e}")

    return False


AUDIO_TYPES = {
    "dialogue": {"dir": "dialogue", "generator": "generate_dialogue", "ext": ".wav"},
    "music": {"dir": "music", "generator": "generate_music", "ext": ".mp3"},
    "sfx": {"dir": "sfx", "generator": "generate_sfx", "ext": ".mp3"},
}

GENERATORS = {
    "generate_dialogue": generate_dialogue,
    "generate_music": generate_music,
    "generate_sfx": generate_sfx,
}


def main():
    parser = argparse.ArgumentParser(description="Generate audio from video-creator prompts")
    parser.add_argument("--dir", type=str, default=".", help="Project directory path")
    parser.add_argument("--dry-run", action="store_true", help="Parse prompts without calling API")
    parser.add_argument("--type", type=str, default="all", choices=["dialogue", "music", "sfx", "all"],
                       help="Which audio type to generate")
    args = parser.parse_args()

    project_dir = Path(args.dir).resolve()
    audio_prompts_dir = project_dir / "prompts" / "07_audio"

    if not audio_prompts_dir.exists():
        print(f"ERROR: No 'prompts/07_audio/' directory found in {project_dir}")
        sys.exit(1)

    # Determine which types to process
    types_to_process = list(AUDIO_TYPES.keys()) if args.type == "all" else [args.type]

    # Collect all prompt files
    all_files = []
    for audio_type in types_to_process:
        info = AUDIO_TYPES[audio_type]
        subdir = audio_prompts_dir / info["dir"]
        if subdir.exists():
            for md_file in sorted(subdir.glob("*.md")):
                all_files.append((md_file, audio_type))

    if not all_files:
        print("No audio prompt files found.")
        return

    print(f"Found {len(all_files)} audio prompts to process.")

    if args.dry_run:
        print("\n[DRY RUN] Validating prompts...\n")
        for filepath, audio_type in all_files:
            sections = parse_prompt_file(filepath)
            has_prompt = bool(sections.get("prompt"))
            print(f"  {'OK' if has_prompt else 'MISSING'}: [{audio_type}] {filepath.name}")
        print("\nDry run complete. No API calls made.")
        return

    # Load API key and initialize client
    api_key = load_env(project_dir)

    from google import genai
    client = genai.Client(api_key=api_key)

    # Process each prompt
    success_count = 0
    fail_count = 0

    for i, (filepath, audio_type) in enumerate(all_files):
        print(f"\n[{i + 1}/{len(all_files)}] [{audio_type}] {filepath.name}")

        sections = parse_prompt_file(filepath)
        if not sections.get("prompt"):
            print("  SKIPPED: No generation prompt found")
            fail_count += 1
            continue

        info = AUDIO_TYPES[audio_type]
        output_dir = project_dir / "audio" / info["dir"]
        output_name = filepath.stem + info["ext"]
        output_path = output_dir / output_name

        generator_fn = GENERATORS[info["generator"]]
        success = generator_fn(client, sections, output_path)

        if success:
            print(f"  SAVED: {output_path.relative_to(project_dir)}")
            success_count += 1
        else:
            print(f"  FAILED: Could not generate {audio_type}")
            fail_count += 1

        # Rate limiting
        if i < len(all_files) - 1:
            time.sleep(3)

    print(f"\nDone. {success_count} succeeded, {fail_count} failed out of {len(all_files)} total.")


if __name__ == "__main__":
    main()
