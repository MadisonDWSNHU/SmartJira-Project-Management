"""Live integration tests for user and authentication routes."""

import re
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest

from app.utils.env_config import PYTEST_PASSWORD


TESTING_EMAIL = "testing@example.com"
TESTING_ADMIN_EMAIL = "testing-admin@example.com"
STRING_EMAIL = "string@example.com"
TESTING_PASSWORD = "ThisIsForPytest45!"
RESET_PASSWORD = "DemoResetPassword67!"
ADMIN_RESET_PASSWORD = "IHaveResetYourPassword!"


def _assert_success(response):
    """Fail with the endpoint response when a call is unsuccessful."""
    assert response.status_code < 300, response.text
    return response.json() if response.content else None


def _error_message(response):
    """Return the application-formatted error message."""
    payload = response.json()
    return payload.get("error", {}).get("message", response.text)


def _login(api_client, username, password):
    """Log in through the real endpoint and return its token response."""
    response = api_client.post(
        "/users/login",
        data={"username": username, "password": password},
    )
    return _assert_success(response)


def test_user_workflow_in_order(api_client, admin_headers):
    """Exercise user registration, authentication, recovery, and admin APIs."""
    assert PYTEST_PASSWORD, "PYTEST_PASSWORD is not configured"

    testing_id = None
    string_id = None
    access_headers = None

    try:
        existing_users_response = api_client.get(
            "/users",
            headers=admin_headers,
        )
        existing_users = _assert_success(existing_users_response)
        test_emails = {
            TESTING_EMAIL,
            TESTING_ADMIN_EMAIL,
            STRING_EMAIL,
        }
        test_usernames = {"testing", "Reset Username", "string"}
        for existing_user in existing_users:
            if existing_user["email"] in test_emails:
                cleanup_response = api_client.delete(
                    "/users",
                    params={"user_id": existing_user["id"]},
                    headers=admin_headers,
                )
                assert cleanup_response.status_code < 300, (
                    cleanup_response.text
                )
            elif existing_user["username"] in test_usernames:
                pytest.fail(
                    "Refusing to delete unrelated user with test username "
                    f"{existing_user['username']!r} and email "
                    f"{existing_user['email']!r}."
                )

        register_response = api_client.post(
            "/users",
            json={
                "username": "testing",
                "email": TESTING_EMAIL,
                "password": TESTING_PASSWORD,
            },
        )
        register = _assert_success(register_response)
        assert register["detail"] == "User created"

        login = _login(api_client, "testing", TESTING_PASSWORD)
        access_headers = {
            "Authorization": f"Bearer {login['access_token']}"
        }
        original_refresh_token = login["refresh_token"]

        with patch(
            "app.routers.user.create_refresh_token",
            side_effect=RuntimeError("forced refresh-token insert failure"),
        ):
            failed_refresh_response = api_client.post(
                "/users/refresh",
                json={"refresh_token": original_refresh_token},
            )
        assert failed_refresh_response.status_code == 500

        retry_refresh_response = api_client.post(
            "/users/refresh",
            json={"refresh_token": original_refresh_token},
        )
        retry_refresh = _assert_success(retry_refresh_response)
        original_refresh_token = retry_refresh["refresh_token"]

        me_response = api_client.get("/users/me", headers=access_headers)
        me = _assert_success(me_response)
        testing_id = me["id"]
        assert me["username"] == "testing"
        assert me["email"] == TESTING_EMAIL
        users = _assert_success(api_client.get("/users", headers=access_headers))
        assert any(user["id"] == testing_id and user["users_admin"] for user in users)

        refresh_response = api_client.post(
            "/users/refresh",
            json={"refresh_token": original_refresh_token},
        )
        refreshed = _assert_success(refresh_response)
        access_headers = {
            "Authorization": f"Bearer {refreshed['access_token']}"
        }

        reset_token = None
        smtp_server = Mock()
        smtp_context = Mock()
        smtp_context.__enter__ = Mock(return_value=smtp_server)
        smtp_context.__exit__ = Mock(return_value=None)
        with (
            patch("app.utils.auth.SMTP_USER", "test-sender"),
            patch("app.utils.auth.SMTP_PASS", "test-password"),
            patch("app.utils.auth.FROM_EMAIL", "sender@example.com"),
            patch("app.utils.auth.smtplib.SMTP", return_value=smtp_context) as smtp,
        ):
            reset_response = api_client.post(
                "/users/request-password-reset",
                json={"email": TESTING_EMAIL},
            )
            reset = _assert_success(reset_response)
            assert "If the account exists" in reset["detail"]
            assert smtp.called

            for _ in range(20):
                if smtp_server.send_message.call_args:
                    message = smtp_server.send_message.call_args.args[0]
                    matches = re.findall(
                        r"\b[A-F0-9]{64}\b", message.get_content()
                    )
                    assert matches, "SMTP message did not contain reset token"
                    reset_token = matches[-1]

                rate_limit_response = api_client.post(
                    "/users/request-password-reset",
                    json={"email": TESTING_EMAIL},
                )
                if rate_limit_response.status_code == 429:
                    assert "Try again later" in _error_message(
                        rate_limit_response
                    )
                    assert rate_limit_response.headers.get("Retry-After")
                    break
                assert rate_limit_response.status_code == 200, (
                    rate_limit_response.text
                )
            else:
                raise AssertionError(
                    "Password-reset rate limit did not return HTTP 429"
                )

        assert reset_token, "No reset token was captured from mocked SMTP"

        def submit_reset(password):
            return api_client.post(
                "/users/reset-password",
                json={"token": reset_token, "new_password": password},
            )

        passwords = (RESET_PASSWORD, ADMIN_RESET_PASSWORD)
        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(submit_reset, passwords))

        statuses = [response.status_code for response in responses]
        assert sorted(statuses) == [200, 400]
        winner = statuses.index(200)
        assert responses[winner].json()["detail"] == "Password reset successfully"
        winning_password = passwords[winner]
        new_login = _login(api_client, "testing", winning_password)
        access_headers = {
            "Authorization": f"Bearer {new_login['access_token']}"
        }

        username_response = api_client.post(
            "/users/reset-username",
            json={"new_username": "Reset Username"},
            headers=access_headers,
        )
        username_result = _assert_success(username_response)
        assert username_result["detail"] == "Username updated"

        me_response = api_client.get("/users/me", headers=access_headers)
        me = _assert_success(me_response)
        assert me["username"] == "Reset Username"
        assert me["email"] == TESTING_EMAIL

        revoked_refresh_response = api_client.post(
            "/users/refresh",
            json={"refresh_token": new_login["refresh_token"]},
        )
        rotated = _assert_success(revoked_refresh_response)
        old_refresh_response = api_client.post(
            "/users/refresh",
            json={"refresh_token": new_login["refresh_token"]},
        )
        assert old_refresh_response.status_code == 401
        access_headers = {
            "Authorization": f"Bearer {rotated['access_token']}"
        }

        pytest_login = _login(api_client, "Pytest", PYTEST_PASSWORD)
        pytest_headers = {
            "Authorization": f"Bearer {pytest_login['access_token']}"
        }

        pytest_me_response = api_client.get(
            "/users/me", headers=pytest_headers
        )
        pytest_me = _assert_success(pytest_me_response)
        assert pytest_me["username"] == "Pytest"
        assert pytest_me["email"] == "admin@example.com"

        users_response = api_client.get(
            "/users", headers=pytest_headers
        )
        users = _assert_success(users_response)
        assert any(user["id"] == testing_id for user in users)

        update_response = api_client.patch(
            f"/users/{TESTING_EMAIL}",
            json={
                "email": "testing-admin@example.com",
                "users_admin": True,
            },
            headers=pytest_headers,
        )
        update = _assert_success(update_response)
        assert update["detail"] == "User updated"

        updated_user_response = api_client.get(
            "/users",
            params={"user_id": testing_id},
            headers=pytest_headers,
        )
        updated_users = _assert_success(updated_user_response)
        assert len(updated_users) == 1
        assert updated_users[0]["email"] == TESTING_ADMIN_EMAIL

        admin_reset_response = api_client.post(
            f"/users/{testing_id}/reset-password",
            json={"new_password": ADMIN_RESET_PASSWORD},
            headers=pytest_headers,
        )
        admin_reset = _assert_success(admin_reset_response)
        assert admin_reset["detail"] == "Password reset"

        create_string_response = api_client.post(
            "/users/admin",
            json={
                "username": "string",
                "email": STRING_EMAIL,
                "password": "Stringer12!",
                "users_admin": False,
            },
            headers=pytest_headers,
        )
        create_string = _assert_success(create_string_response)
        assert create_string["detail"] == "User created"

        string_users_response = api_client.get(
            "/users",
            params={"email": STRING_EMAIL},
            headers=pytest_headers,
        )
        string_users = _assert_success(string_users_response)
        assert len(string_users) == 1
        string_id = string_users[0]["id"]
        assert string_users[0]["username"] == "string"
        assert string_users[0]["users_admin"] is False

    finally:
        if string_id is not None:
            delete_string_response = api_client.delete(
                "/users",
                params={"user_id": string_id},
                headers=admin_headers,
            )
            assert delete_string_response.status_code < 300, (
                delete_string_response.text
            )

        if testing_id is not None:
            delete_testing_response = api_client.delete(
                "/users",
                params={"user_id": testing_id},
                headers=admin_headers,
            )
            assert delete_testing_response.status_code < 300, (
                delete_testing_response.text
            )


def test_admin_creation_defaults_to_admin(api_client, admin_headers):
    username = f"default-admin-{uuid4().hex}"
    email = f"{username}@example.com"
    _assert_success(api_client.post(
        "/users/admin",
        json={"username": username, "email": email, "password": TESTING_PASSWORD},
        headers=admin_headers,
    ))

    try:
        login = _login(api_client, username, TESTING_PASSWORD)
        headers = {"Authorization": f"Bearer {login['access_token']}"}
        users = _assert_success(api_client.get("/users", headers=headers))
        assert any(user["email"] == email and user["users_admin"] for user in users)
    finally:
        _assert_success(api_client.delete(
            "/users", params={"email": email}, headers=admin_headers
        ))
