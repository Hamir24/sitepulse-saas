"""Focused regression checks for SitePulse security and mail handling."""
import os
import tempfile
import unittest
from unittest.mock import patch
from urllib.request import Request

import audit_engine
import mailer

_test_db_dir = tempfile.TemporaryDirectory()
with patch.dict(os.environ, {
    "DATABASE_PATH": os.path.join(_test_db_dir.name, "sitepulse-test.db"),
    "ADMIN_PASSWORD": "test-only-password",
}):
    import server


class AuditUrlTests(unittest.TestCase):
    def test_public_ip_is_normalized(self):
        self.assertEqual(
            audit_engine.validate_public_http_url("8.8.8.8"),
            "https://8.8.8.8/"
        )

    def test_private_and_reserved_addresses_are_rejected(self):
        for url in (
            "http://127.0.0.1/",
            "http://10.1.2.3/",
            "http://169.254.169.254/latest/meta-data/",
            "http://192.168.1.5/",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    audit_engine.validate_public_http_url(url)

    def test_non_http_protocol_and_nonstandard_port_are_rejected(self):
        with self.assertRaises(ValueError):
            audit_engine.validate_public_http_url("file:///etc/passwd")
        with self.assertRaises(ValueError):
            audit_engine.validate_public_http_url("https://8.8.8.8:8443/")

    def test_redirect_to_local_address_is_rejected(self):
        request = Request("https://8.8.8.8/")
        handler = audit_engine.SafeRedirectHandler()
        with self.assertRaises(ValueError):
            handler.redirect_request(
                request, None, 302, "Found", {}, "http://127.0.0.1/"
            )

    def test_connection_uses_the_validated_ip_not_the_hostname(self):
        connection = audit_engine.PinnedHTTPConnection("example.com", timeout=1)
        with patch(
            "audit_engine._resolve_public_addresses",
            return_value=("example.com", ["93.184.216.34"]),
        ) as resolve, patch(
            "audit_engine.socket.create_connection", return_value=object()
        ) as create_connection:
            connection.connect()
        resolve.assert_called_once_with("example.com", 80)
        self.assertEqual(create_connection.call_args.args[0], ("93.184.216.34", 80))

    def test_invalid_target_returns_error_without_fetching(self):
        result = audit_engine.run_audit("http://127.0.0.1/")
        self.assertFalse(result["success"])
        self.assertIn("privées", result["error"])


class SendReportRouteTests(unittest.TestCase):
    def _make_handler(self, user, body):
        handler = object.__new__(server.SaaSHandler)
        handler.path = "/api/send-test-email"
        handler._read_json_body = lambda: body
        handler._get_auth_user = lambda: (user, "test-token" if user else None)
        handler._rate_limited = lambda *args: False
        handler._send_json = lambda payload, status=200: (payload, status)
        return handler

    @patch("server.send_audit_email")
    def test_report_email_requires_login(self, send_email):
        handler = self._make_handler(None, {
            "email": "attacker@example.com",
            "url": "https://8.8.8.8/",
            "audit_data": {"score": 80},
        })
        payload, status = handler.do_POST()
        self.assertEqual(status, 401)
        self.assertFalse(payload["success"])
        send_email.assert_not_called()

    @patch("server.send_audit_email", return_value=(True, "sent"))
    def test_report_is_sent_only_to_authenticated_account(self, send_email):
        handler = self._make_handler(
            {"email": "owner@example.com", "name": "Owner"},
            {
                "email": "attacker@example.com",
                "url": "https://8.8.8.8/",
                "audit_data": {"score": 80},
            },
        )
        payload, status = handler.do_POST()
        self.assertEqual(status, 200)
        self.assertTrue(payload["success"])
        self.assertEqual(send_email.call_args.args[0], "owner@example.com")
        self.assertEqual(send_email.call_args.args[1], "Owner")


class MailHandlingTests(unittest.TestCase):
    def test_html_escapes_user_controlled_fields(self):
        report = mailer.generate_email_html(
            "<script>alert(1)</script>",
            "https://example.com/?q=<img src=x>",
            {
                "score": 70,
                "metrics": {"cms_detected": "<svg onload=alert(1)>"},
                "alertes": ["<script>alert(2)</script>"],
                "recommandations": ["<img src=x onerror=alert(3)>"],
            },
        )
        self.assertNotIn("<script>", report)
        self.assertNotIn("<svg", report)
        self.assertNotIn("<img", report)
        self.assertIn("&lt;script&gt;", report)

    def test_environment_overrides_config_file(self):
        with patch.dict(os.environ, {
            "RESEND_API_KEY": "test-key",
            "SMTP_PORT": "2525",
        }):
            config = mailer.get_email_config()
        self.assertEqual(config["resend_api_key"], "test-key")
        self.assertEqual(config["smtp_port"], 2525)

    def test_email_header_injection_is_rejected(self):
        sent, message = mailer.send_audit_email(
            "client@example.com\r\nBcc: attacker@example.com",
            "Client",
            "https://example.com",
            {"score": 80},
        )
        self.assertFalse(sent)
        self.assertEqual(message, "Adresse e-mail invalide")


if __name__ == "__main__":
    unittest.main()
