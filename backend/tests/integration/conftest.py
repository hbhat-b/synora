from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.permissions import RoleName
from app.auth.service import create_user_with_workspace
from app.db.base import Base
from app.db.models import WorkspaceMembership
from app.db.session import get_engine, session_scope

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PASSWORD = "Integration-Pass-42"


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    if "synora_test" not in os.environ.get("SYNORA_DATABASE_URL", ""):
        pytest.skip("SYNORA_TEST_DATABASE_URL must point at a dedicated synora_test database")
    environment = {**os.environ, "SYNORA_MIGRATION_DATABASE_URL": os.environ["SYNORA_DATABASE_URL"]}
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        env=environment,
        check=True,
        capture_output=True,
    )


@pytest.fixture(autouse=True)
def clean_tables(migrated_database: None) -> Iterator[None]:
    yield
    tables = [table.name for table in Base.metadata.sorted_tables if table.name != "roles"]
    with get_engine().begin() as connection:
        connection.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))


@pytest.fixture
def app_client() -> Iterator[TestClient]:
    from app.main import create_app

    with TestClient(create_app(), base_url="http://testserver") as client:
        yield client


@dataclass
class Account:
    email: str
    workspace_id: str
    client: TestClient

    def csrf(self) -> dict[str, str]:
        return {"x-synora-csrf": self.client.cookies.get("synora_csrf", "")}

    def post(self, url: str, **kwargs: object) -> object:
        return self.client.post(url, headers=self.csrf(), **kwargs)  # type: ignore[arg-type]


def make_account(email: str, workspace: str, role: RoleName = RoleName.OWNER) -> Account:
    from app.main import create_app

    with session_scope() as db:
        _, ws = create_user_with_workspace(
            db,
            email=email,
            password=PASSWORD,
            display_name=email.split("@")[0],
            workspace_name=workspace,
            role=RoleName.OWNER,
        )
        workspace_id = str(ws.id)
        if role != RoleName.OWNER:
            membership = db.query(WorkspaceMembership).filter_by(workspace_id=ws.id).one()
            membership.role_name = role.value
    client = TestClient(create_app(), base_url="http://testserver")
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return Account(email=email, workspace_id=workspace_id, client=client)


@pytest.fixture
def alice() -> Account:
    return make_account("alice@example.com", "Alice Studio")


@pytest.fixture
def bob() -> Account:
    return make_account("bob@example.com", "Bob Media")
