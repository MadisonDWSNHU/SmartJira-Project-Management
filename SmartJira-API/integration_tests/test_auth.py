"""Tests for authentication helpers."""

from unittest.mock import Mock, patch
from app.utils import auth


def test_password_reset_email_uses_smtp_timeout():
    """Password-reset email delivery uses a bounded SMTP connection."""

    smtp_server = Mock()
    smtp_context = Mock()
    smtp_context.__enter__ = Mock(return_value=smtp_server)
    smtp_context.__exit__ = Mock(return_value=None)

    with (
        patch.object(auth, "SMTP_USER", "smtp-user"),
        patch.object(auth, "SMTP_PASS", "smtp-password"),
        patch.object(
            auth.smtplib, "SMTP", return_value=smtp_context
        ) as smtp,
    ):
        auth.send_password_reset_email("user@example.com", "ABC123")

    smtp.assert_called_once_with(auth.SMTP_HOST, auth.SMTP_PORT, timeout=10)
    smtp_server.starttls.assert_called_once_with()
    smtp_server.login.assert_called_once_with("smtp-user", "smtp-password")
    smtp_server.send_message.assert_called_once()
