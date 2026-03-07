from __future__ import annotations

import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.routes import chat as chat_routes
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
        assert forgot.status_code == 200, forgot.text
        assert forgot.json()["message"] == "Password reset email sent if account exists"

        reset_token = os.getenv("TEST_RESET_TOKEN", "")
        reset = client.post(
            "/auth/reset-password",
            json={"token": reset_token or "invalid-token", "new_password": "Temporary123!"},
        )
        if reset_token:
            assert reset.status_code == 200, reset.text
        else:
            assert reset.status_code in {400, 401}, reset.text


@REQUIRES_PERSISTENT_ENV
def test_chat_message_roundtrip_contract_smoke(monkeypatch: pytest.MonkeyPatch) -> None:
    project_id = os.getenv("TEST_PROJECT_ID", "")
    if not project_id:
        pytest.skip("TEST_PROJECT_ID is required for chat persistence smoke checks")

    class FakeIdeationChatService:
        def __init__(self, chat_repo: object) -> None:
            self.chat_repo = chat_repo

        async def process_message(self, _: object, content: str) -> SimpleNamespace:
            return SimpleNamespace(
                assistant_content=f"persistent-smoke-reply:{content}",
                metadata={"type": "assistant", "source": "persistent-smoke"},
            )

    headers = _auth_headers()
    unique_content = f"Persistent chat smoke {uuid4()}"
    monkeypatch.setattr(chat_routes, "IdeationChatService", FakeIdeationChatService)

    with TestClient(app) as client:
        before = client.get(
            f"/projects/{project_id}/messages",
            headers=headers,
            params={"page": 1, "page_size": 1},
        )
        assert before.status_code == 200, before.text
        before_total = before.json()["total"]

        sent = client.post(
            f"/projects/{project_id}/messages",
            headers=headers,
            json={"content": unique_content},
        )
        assert sent.status_code == 200, sent.text
        sent_payload = sent.json()
        assert sent_payload["project_id"] == project_id
        assert sent_payload["content"] == f"persistent-smoke-reply:{unique_content}"

        after = client.get(
            f"/projects/{project_id}/messages",
            headers=headers,
            params={"page": 1, "page_size": 1},
        )
        assert after.status_code == 200, after.text
        after_total = after.json()["total"]
        assert after_total >= before_total + 2

        last_page = max(1, (after_total + 49) // 50)
        history = client.get(
            f"/projects/{project_id}/messages",
            headers=headers,
            params={"page": last_page, "page_size": 50},
        )
        assert history.status_code == 200, history.text
        items = history.json()["items"]
        assert any(item["role"] == "user" and item["content"] == unique_content for item in items)
        assert any(
            item["role"] in {"assistant", "ai"}
            and item["content"] == f"persistent-smoke-reply:{unique_content}"
            for item in items
        )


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
