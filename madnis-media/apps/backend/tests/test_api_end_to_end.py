from __future__ import annotations

from fastapi.testclient import TestClient

from .test_api_contracts import _create_project, _signup_and_token


def test_app_boot_and_health(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"


def test_project_export_and_access_flow(client: TestClient) -> None:
    owner_token = _signup_and_token(client, "owner@example.com")
    other_token = _signup_and_token(client, "other@example.com")

    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    project_id = _create_project(client, owner_token, "Private Project")

    owner_project = client.get(f"/projects/{project_id}", headers=owner_headers)
    assert owner_project.status_code == 200

    denied_project = client.get(f"/projects/{project_id}", headers=other_headers)
    assert denied_project.status_code == 403

    export_job = client.post(
        f"/projects/{project_id}/export",
        json={"format": "mp4", "resolution": "1080p"},
        headers=owner_headers,
    )
    assert export_job.status_code == 201

    export_id = export_job.json()["id"]
    export_status = client.get(f"/exports/{export_id}/status", headers=owner_headers)
    assert export_status.status_code == 200
