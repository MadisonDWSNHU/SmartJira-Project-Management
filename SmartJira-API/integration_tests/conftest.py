"""Shared fixtures for integration tests against a disposable database."""

from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.database.grabbers import create_user, get_user_by_username
from app.database.setup import get_connection
from app.main import app
from app.utils.auth import hash_password
from app.utils.env_config import PYTEST_PASSWORD


@pytest.fixture(scope="module")
def api_client():
    """Create a client for the real FastAPI application."""
    if not PYTEST_PASSWORD:
        pytest.skip("Set PYTEST_PASSWORD and configure a disposable PostgreSQL database to run integration tests")
    with TestClient(app) as test_client:
        with closing(get_connection()) as db:
            if get_user_by_username("Pytest", db) is None:
                create_user(db, "admin@example.com", "Pytest", hash_password(PYTEST_PASSWORD), True)
        yield test_client


def _admin_headers(api_client: TestClient) -> dict[str, str]:
    """Log in as the real Pytest admin account and return auth headers."""
    if not PYTEST_PASSWORD:
        pytest.fail("PYTEST_PASSWORD is not configured")

    response = api_client.post(
        "/users/login",
        data={
            "username": "Pytest",
            "password": PYTEST_PASSWORD,
        },
    )
    assert response.status_code == 200, response.text

    token = response.json().get("access_token")
    if not token:
        pytest.fail("Pytest admin login did not return an access token")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def admin_headers(api_client):
    """Return authorization headers for the real Pytest admin account."""
    return _admin_headers(api_client)
