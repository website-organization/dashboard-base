import unittest
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask, g
from werkzeug.exceptions import BadRequest, Conflict

from app.mail_recovery_state import recovery_serializer, recovery_snapshot, verify_recovery_token


class MailRecoveryTokenCases(unittest.TestCase):
    def setUp(self):
        self.application = Flask(__name__)
        self.application.secret_key = "own-isolated-mail-recovery-key"
        self.delivery = SimpleNamespace(
            id=7, message_id="<own@example.invalid>", provider_draft_id="own-draft", content_sha256="a" * 64, attempted_at=None
        )

    def test_recovery_confirmation_binds_actor_delivery_draft_content_and_attempt(self):
        with self.application.app_context():
            g.user = SimpleNamespace(id=1)
            token = recovery_serializer().dumps(recovery_snapshot(self.delivery))
            self.assertIsNone(verify_recovery_token(self.delivery, token))
            for field, value in [
                ("id", 8),
                ("message_id", "<changed@example.invalid>"),
                ("provider_draft_id", "changed-draft"),
                ("content_sha256", "b" * 64),
                ("attempted_at", datetime(2026, 1, 1, tzinfo=UTC)),
            ]:
                before = getattr(self.delivery, field)
                try:
                    setattr(self.delivery, field, value)
                    with self.subTest(field=field), self.assertRaises(Conflict):
                        verify_recovery_token(self.delivery, token)
                finally:
                    setattr(self.delivery, field, before)
            g.user.id = 2
            with self.assertRaises(Conflict):
                verify_recovery_token(self.delivery, token)

    def test_recovery_confirmation_expiration_type_and_signature_boundaries(self):
        with self.application.app_context():
            g.user = SimpleNamespace(id=1)
            with patch("itsdangerous.timed.time.time", return_value=1000):
                token = recovery_serializer().dumps(recovery_snapshot(self.delivery))
            for now, valid in [(999, False), (1000, True), (1299, True), (1300, True), (1301, False)]:
                with self.subTest(age=now - 1000), patch("itsdangerous.timed.time.time", return_value=now):
                    if valid:
                        self.assertIsNone(verify_recovery_token(self.delivery, token))
                    else:
                        with self.assertRaises(Conflict):
                            verify_recovery_token(self.delivery, token)
            for value in [None, [], 1, "", "a" * 2001]:
                with self.subTest(value=value), self.assertRaises(BadRequest):
                    verify_recovery_token(self.delivery, value)
            with self.assertRaises(Conflict):
                verify_recovery_token(self.delivery, "tampered")
