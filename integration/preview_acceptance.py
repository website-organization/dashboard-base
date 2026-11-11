import fcntl
import time
from copy import deepcopy
from unittest.mock import patch

from app.build_progress import build_lock
from app.database import database
from app.models import AuditLog, PortalAcceptance
from app.portal_acceptance_state import ordering_ready, valid_acceptance
from app.portal_candidate import acceptance_serializer
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualPreviewAcceptanceCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.preview = ready_preview(self)

    def accept(self, token=None, confirmed="true"):
        return self.client.post(
            "/portal/accept",
            data={"confirmation_token": self.preview.token if token is None else token, "confirmed": confirmed, "csrf_token": self.preview.csrf},
        )

    def test_real_approval_acceptance_and_idempotent_repeat_bind_exported_artifact(self):
        response = self.accept()
        self.assertEqual(response.status_code, 200, response.json)
        identifier = response.json["id"]
        self.assertEqual(self.accept().json["id"], identifier)
        self.assertEqual(database.session.query(PortalAcceptance).count(), 1)
        record = database.session.get(PortalAcceptance, identifier)
        self.assertTrue(valid_acceptance(record))
        self.assertEqual(record.publication, self.preview.publication)
        self.assertEqual(record.artifact["slug"], self.preview.customer.slug)
        self.assertEqual(len(record.artifact["archive_sha256"]), 64)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_PREVIEW_ACCEPTED").count(), 1)
        self.assertEqual(self.preview.customer.preview_status, "ACCEPTED")
        self.assertTrue(ordering_ready(self.preview.customer))

    def test_explicit_confirmation_and_signed_customer_identity_are_required(self):
        self.assertEqual(self.accept(confirmed="false").status_code, 400)
        for token in ["", "invalid", "x" * 12000, "x" * 12001]:
            with self.subTest(token_length=len(token)):
                self.assertEqual(self.accept(token=token).status_code, 403)
        original = acceptance_serializer().loads(self.preview.token)
        for changes in [{"customer_id": "other"}, {"identity": "wrong"}, {"build_id": True}, {"build_id": 2147483648}, {"extra": True}]:
            with self.subTest(changes=changes):
                token = acceptance_serializer().dumps({**deepcopy(original), **changes})
                self.assertEqual(self.accept(token=token).status_code, 403)
                self.assertEqual(database.session.query(PortalAcceptance).count(), 0)

    def test_expired_signed_token_cannot_create_acceptance(self):
        selected = acceptance_serializer().loads(self.preview.token)
        with patch("itsdangerous.timed.time.time", return_value=time.time() - 1801):
            expired = acceptance_serializer().dumps(selected)
        self.assertEqual(self.accept(token=expired).status_code, 403)
        self.assertEqual(database.session.query(PortalAcceptance).count(), 0)

    def test_changed_release_or_exported_bytes_reject_old_confirmation(self):
        (self.preview.release / "index.html").write_text("Own changed bytes after preview confirmation")
        self.assertEqual(self.accept().status_code, 409)
        self.assertEqual(database.session.query(PortalAcceptance).count(), 0)
        self.assertFalse(ordering_ready(self.preview.customer))

    def test_missing_or_stale_health_cannot_be_accepted(self):
        from datetime import UTC, datetime, timedelta

        for attribute, value in [
            ("checked_at", datetime.now(UTC) - timedelta(hours=24, seconds=1)),
            ("status", "FAILED"),
            ("commit_sha", "c" * 40),
            ("url", "https://other.example.org"),
        ]:
            with self.subTest(attribute=attribute):
                original = getattr(self.preview.health, attribute)
                try:
                    setattr(self.preview.health, attribute, value)
                    database.session.commit()
                    self.assertEqual(self.accept().status_code, 409)
                    self.assertEqual(database.session.query(PortalAcceptance).count(), 0)
                finally:
                    setattr(self.preview.health, attribute, original)
                    database.session.commit()
        database.session.delete(self.preview.health)
        database.session.commit()
        self.assertEqual(self.accept().status_code, 409)
        self.assertEqual(database.session.query(PortalAcceptance).count(), 0)

    def test_build_and_filesystem_version_locks_prevent_concurrent_mutation(self):
        with build_lock(self.preview.build.id):
            self.assertEqual(self.accept().status_code, 409)
        path = self.preview.root / ".locks" / (self.preview.customer.slug + ".lock")
        with path.open("rb") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                self.assertEqual(self.accept().status_code, 409)
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)
        self.assertEqual(self.accept().status_code, 200)

    def test_tampered_saved_acceptance_cannot_be_reused_for_ordering(self):
        self.assertEqual(self.accept().status_code, 200)
        record = database.session.query(PortalAcceptance).one()
        record.content_sha256 = "0" * 64
        database.session.commit()
        self.assertEqual(self.accept().status_code, 409)
        self.assertFalse(ordering_ready(self.preview.customer))
        self.assertEqual(database.session.query(PortalAcceptance).count(), 1)
