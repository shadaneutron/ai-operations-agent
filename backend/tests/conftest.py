import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/test.db")
os.environ.setdefault("JWT_SECRET", "test-secret-with-enough-length-123456")
# API tests build their own documents; provisioning is covered separately.
os.environ.setdefault("WASL_KB_SNAPSHOT", "off")

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine, init_db
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    init_db()
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, email: str = "owner@example.com", workspace: str = "Acme Ops") -> dict:
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Test Owner",
            "password": "password123",
            "workspace_name": workspace,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(auth: dict) -> dict:
    return {
        "Authorization": f"Bearer {auth['access_token']}",
        "X-Workspace-Id": auth["workspaces"][0]["id"],
    }
