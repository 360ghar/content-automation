#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import httpx


REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_ROOT = REPO_ROOT / "apps" / "backend"
DEFAULT_STORAGE_ROOT = (BACKEND_ROOT / "storage").resolve()
DEFAULT_API_BASE_URL = os.getenv("SMOKE_API_BASE_URL", "http://localhost:8000")
DEFAULT_TIMEOUT_SECONDS = int(os.getenv("SMOKE_POLL_TIMEOUT_SECONDS", "1800"))
DEFAULT_POLL_INTERVAL_SECONDS = float(os.getenv("SMOKE_POLL_INTERVAL_SECONDS", "5"))
AUTH_TOKEN = os.getenv("SMOKE_AUTH_TOKEN") or os.getenv("TEST_AUTH_TOKEN")
IDEA_PROMPT = (
    "Create a 15-second cinematic product teaser for a baby sleep monitor called Halo Nest. "
    "Use one main character: a peaceful infant named Luna in a moonlit nursery. "
    "Story beats: close-up of Luna sleeping, the monitor glows softly, a parent checks the app, "
    "then the nursery settles into a calm wide shot. Visual tone: premium, dreamy, soft blue and gold, "
    "gentle camera motion, realistic live-action look. Audience: parents shopping for premium baby tech. "
    "Technical specs: 16:9, 1080p, 24fps, no dialogue, no music required."
)


def _env_truthy(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _have_video_provider() -> bool:
    return any(
        os.getenv(name)
        for name in (
            "VEO3_API_URL",
            "VIDEO_PROVIDER_API_URL",
            "VIDEO_PROVIDER_FALLBACK_API_URL",
        )
    )


def _have_assembly_backend() -> bool:
    if os.getenv("ASSEMBLY_API_URL"):
        return True
    if not _env_truthy("ASSEMBLY_USE_LOCAL_FFMPEG", True):
        return False
    ffmpeg_bin = os.getenv("ASSEMBLY_FFMPEG_BIN", "ffmpeg")
    ffprobe_bin = os.getenv("ASSEMBLY_FFPROBE_BIN", "ffprobe")
    return bool(shutil.which(ffmpeg_bin) and shutil.which(ffprobe_bin))


def _readiness_blockers() -> list[str]:
    blockers: list[str] = []
    if not _have_video_provider():
        blockers.append("No live video provider env var is configured.")
    if not _have_assembly_backend():
        blockers.append("No live assembly backend is available (ASSEMBLY_API_URL or local ffmpeg/ffprobe).")
    if not AUTH_TOKEN:
        blockers.append("SMOKE_AUTH_TOKEN or TEST_AUTH_TOKEN is required.")
    return blockers


def _request(
    client: httpx.Client,
    method: str,
    path: str,
    *,
    headers: dict[str, str],
    json_body: dict[str, Any] | None = None,
) -> httpx.Response:
    response = client.request(method, f"{DEFAULT_API_BASE_URL}{path}", headers=headers, json=json_body)
    response.raise_for_status()
    return response


def _create_project(client: httpx.Client, headers: dict[str, str]) -> str:
    response = _request(
        client,
        "POST",
        "/projects",
        headers=headers,
        json_body={
            "name": f"Live Video Smoke {int(time.time())}",
            "description": IDEA_PROMPT,
            "target_stage": "assembly",
            "skip_audio": True,
            "target_duration": 15,
            "aspect_ratio": "16:9",
            "resolution": "1080p",
            "frame_rate": 24,
        },
    )
    payload = response.json()
    return str(payload["id"])


def _send_ideation_message(client: httpx.Client, headers: dict[str, str], project_id: str) -> dict[str, Any]:
    response = _request(
        client,
        "POST",
        f"/projects/{project_id}/messages",
        headers=headers,
        json_body={"content": IDEA_PROMPT},
    )
    return response.json()


def _answer_clarifications(metadata: dict[str, Any]) -> str:
    questions = metadata.get("questions") or []
    answers: list[str] = []
    for question in questions:
        prompt = str(question.get("question") or "").strip()
        options = question.get("options") or []
        if options:
            answers.append(f"{prompt} {options[0]}")
        elif prompt:
            answers.append(f"{prompt} Premium dreamy live-action, parents, 15 seconds, moonlit nursery.")
    return " ".join(answers) or (
        "Keep it premium dreamy live-action in a moonlit nursery for parents, with one infant, 15 seconds, 16:9, 1080p, 24fps."
    )


def _wait_for_pipeline(client: httpx.Client, headers: dict[str, str], project_id: str) -> dict[str, Any]:
    deadline = time.time() + DEFAULT_TIMEOUT_SECONDS
    last_payload: dict[str, Any] | None = None
    while time.time() < deadline:
        response = _request(client, "GET", f"/projects/{project_id}/pipeline", headers=headers)
        payload = response.json()
        last_payload = payload
        status = str(payload.get("status") or "")
        current_phase = str(payload.get("current_phase") or "")
        print(json.dumps({"status": status, "phase": current_phase}, indent=2))
        if status == "completed":
            return payload
        if status in {"failed", "checkpoint", "cancelled", "paused"}:
            raise RuntimeError(f"Pipeline stopped with status={status}: {json.dumps(payload, indent=2)}")
        time.sleep(DEFAULT_POLL_INTERVAL_SECONDS)
    raise TimeoutError(f"Pipeline did not complete within {DEFAULT_TIMEOUT_SECONDS}s: {json.dumps(last_payload or {}, indent=2)}")


def _verify_outputs(project_id: str) -> dict[str, Any]:
    storage_root = Path(os.getenv("SMOKE_STORAGE_ROOT", str(DEFAULT_STORAGE_ROOT))).resolve()
    project_root = storage_root / "projects" / project_id
    video_dir = project_root / "video_clips"
    exports_dir = project_root / "exports"
    clip_paths = sorted(video_dir.glob("*.mp4"))
    final_export = exports_dir / "final_export.mp4"

    if not clip_paths:
        raise FileNotFoundError(f"No video clips found under {video_dir}")
    if not final_export.exists():
        raise FileNotFoundError(f"Missing final export at {final_export}")

    return {
        "project_id": project_id,
        "video_clips": [str(path) for path in clip_paths],
        "final_export": str(final_export),
    }


def main() -> int:
    blockers = _readiness_blockers()
    if blockers:
        print(json.dumps({"ready": False, "blockers": blockers}, indent=2))
        return 2

    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    with httpx.Client(timeout=httpx.Timeout(120.0)) as client:
        project_id = _create_project(client, headers)
        print(json.dumps({"created_project_id": project_id}, indent=2))

        first_reply = _send_ideation_message(client, headers, project_id)
        metadata = first_reply.get("metadata") or {}
        response_type = str(metadata.get("type") or "")

        if response_type == "clarification_required":
            follow_up = _answer_clarifications(metadata)
            second_reply = _request(
                client,
                "POST",
                f"/projects/{project_id}/messages",
                headers=headers,
                json_body={"content": follow_up},
            ).json()
            metadata = second_reply.get("metadata") or {}
            response_type = str(metadata.get("type") or "")

        if response_type == "brief_ready_blocked":
            print(json.dumps(metadata.get("pipeline_readiness") or {}, indent=2))
            return 3
        if response_type != "brief_ready":
            print(json.dumps(first_reply, indent=2))
            raise RuntimeError(f"Unexpected ideation response type: {response_type or 'unknown'}")

        _wait_for_pipeline(client, headers, project_id)
        outputs = _verify_outputs(project_id)
        print(json.dumps({"ready": True, "outputs": outputs}, indent=2))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
