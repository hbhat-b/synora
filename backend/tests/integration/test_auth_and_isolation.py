from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.permissions import RoleName
from app.db.models import AuditEvent
from app.db.session import session_scope
from tests.conftest import generate_tone
from tests.integration.conftest import Account, make_account

pytestmark = pytest.mark.integration


def test_initial_setup_then_registration_closed(app_client: TestClient) -> None:
    assert app_client.get("/api/v1/auth/setup").json()["setup_required"] is True
    payload = {
        "email": "first@example.com",
        "password": "First-Owner-Pass1",
        "display_name": "First",
        "workspace_name": "First WS",
    }
    created = app_client.post("/api/v1/auth/register", json=payload)
    assert created.status_code == 201
    assert created.json()["user"]["workspace"]["role"] == "owner"
    second = TestClient(app_client.app).post(
        "/api/v1/auth/register", json={**payload, "email": "second@example.com"}
    )
    assert second.status_code == 403


def test_unauthenticated_requests_are_rejected(app_client: TestClient) -> None:
    assert app_client.get("/api/v1/projects").status_code == 401
    assert app_client.get("/api/v1/assets").status_code == 401


def test_cookie_mutation_requires_csrf(alice: Account) -> None:
    response = alice.client.post("/api/v1/projects", json={"name": "No CSRF"})
    assert response.status_code == 403
    response = alice.client.post(
        "/api/v1/projects", json={"name": "With CSRF"}, headers=alice.csrf()
    )
    assert response.status_code == 201


def test_refresh_rotation_detects_reuse(alice: Account) -> None:
    old_refresh = alice.client.cookies.get("synora_refresh")
    rotated = alice.client.post("/api/v1/auth/refresh")
    assert rotated.status_code == 200
    replay = TestClient(alice.client.app).post(
        "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert replay.status_code == 401
    assert alice.client.get("/api/v1/auth/me").status_code == 401


def test_logout_revokes_session(alice: Account) -> None:
    assert alice.client.post("/api/v1/auth/logout", headers=alice.csrf()).status_code == 200
    assert alice.client.get("/api/v1/auth/me").status_code == 401


def test_cross_workspace_project_access_is_denied(alice: Account, bob: Account) -> None:
    created = alice.client.post("/api/v1/projects", json={"name": "Secret"}, headers=alice.csrf())
    project_id = created.json()["id"]
    assert bob.client.get(f"/api/v1/projects/{project_id}").status_code == 404
    patch = bob.client.patch(
        f"/api/v1/projects/{project_id}", json={"name": "pwned"}, headers=bob.csrf()
    )
    assert patch.status_code == 404
    assert (
        bob.client.delete(f"/api/v1/projects/{project_id}", headers=bob.csrf()).status_code == 404
    )
    assert bob.client.get("/api/v1/projects").json()["total"] == 0


def test_cross_workspace_asset_access_is_denied(
    alice: Account, bob: Account, tmp_path: Path
) -> None:
    tone = generate_tone(tmp_path / "tone.wav")
    with tone.open("rb") as handle:
        upload = alice.client.post(
            "/api/v1/assets/upload",
            files={"file": ("tone.wav", handle, "audio/wav")},
            headers=alice.csrf(),
        )
    assert upload.status_code == 201, upload.text
    asset_id = upload.json()["id"]
    assert bob.client.get(f"/api/v1/assets/{asset_id}").status_code == 404
    assert bob.client.get(f"/api/v1/assets/{asset_id}/content").status_code == 404
    assert bob.client.delete(f"/api/v1/assets/{asset_id}", headers=bob.csrf()).status_code == 404


def test_viewer_cannot_write() -> None:
    viewer = make_account("viewer@example.com", "Viewer WS", RoleName.VIEWER)
    assert viewer.client.get("/api/v1/projects").status_code == 200
    response = viewer.client.post("/api/v1/projects", json={"name": "x"}, headers=viewer.csrf())
    assert response.status_code == 403


def test_audit_records_login_and_project_events(alice: Account) -> None:
    alice.client.post("/api/v1/projects", json={"name": "Audited"}, headers=alice.csrf())
    with session_scope() as db:
        actions = set(db.scalars(select(AuditEvent.action)))
    assert {"auth.login", "project.create"} <= actions
