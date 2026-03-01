from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from app.main import app

REQUIRES_PERSISTENT_ENV = pytest.mark.skipif(
    not os.getenv("RUN_PERSISTENT_SMOKE"),
    reason=(
        "Set RUN_PERSISTENT_SMOKE=1 with real backend env "
        "to run persistent integration smoke tests."
    ),
)


def _auth_headers() -> dict[str, str]:
    token = os.getenv("TEST_AUTH_TOKEN", "")
    if not token:
        pytest.skip("TEST_AUTH_TOKEN is required for persistent integration tests")
    return {"Authorization": f"Bearer {token}"}


@REQUIRES_PERSISTENT_ENV
def test_persistent_api_contract_smoke() -> None:
    headers = _auth_headers()
    with TestClient(app) as client:
        projects = client.get("/projects", headers=headers)
        assert projects.status_code == 200, projects.text
        payload = projects.json()
        assert isinstance(payload.get("items"), list)
        assert "page" in payload and "page_size" in payload


@REQUIRES_PERSISTENT_ENV
def test_auth_reset_password_contract_regression() -> None:
    email = os.getenv("TEST_RESET_EMAIL", "")
    if not email:
        pytest.skip("TEST_RESET_EMAIL is required for reset-password regression checks")

    with TestClient(app) as client:
        forgot = client.post("/auth/forgot-password", json={"email": email})
        assert forgot.status_code in {200, 202}, forgot.text

        reset_token = os.getenv("TEST_RESET_TOKEN", "invalid-token")
        reset = client.post(
            "/auth/reset-password",
            json={"token": reset_token, "new_password": "Temporary123!"},
        )
        assert reset.status_code in {200, 400, 401, 404}, reset.text


@REQUIRES_PERSISTENT_ENV
def test_checkpoint_approval_and_regeneration_transitions() -> None:
    project_id = os.getenv("TEST_PROJECT_ID", "")
    if not project_id:
        pytest.skip("TEST_PROJECT_ID is required for checkpoint transition checks")

    headers = _auth_headers()
    with TestClient(app) as client:
        start = client.post(f"/projects/{project_id}/pipeline/start", headers=headers)
        assert start.status_code in {200, 409}, start.text

        approve = client.post(
            f"/projects/{project_id}/pipeline/brief/approve",
            headers=headers,
            json={"notes": "Persistent checkpoint approve smoke"},
        )
        assert approve.status_code in {200, 409}, approve.text

        regen = client.post(
            f"/projects/{project_id}/pipeline/assets/regenerate",
            headers=headers,
            json={"asset_ids": [], "feedback": "Persistent checkpoint regenerate smoke"},
        )
        assert regen.status_code in {200, 400, 409}, regen.text
