"""Live integration tests for daemon routes."""


def test_send_sync_schedules_to_daemon(api_client, admin_headers):
    """Send the configured sync schedules to the real daemon."""
    response = api_client.post(
        "/daemon/send-schedule/",
        headers=admin_headers,
    )

    assert response.status_code < 300, response.text
    payload = response.json()
    assert payload["detail"] == (
        "Project sync schedules sent to daemon."
    )
