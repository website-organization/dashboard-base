from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.database import database
from app.mail_delivery import deliver_mail
from app.mail_errors import MailDeliveryUncertain
from app.models import AuditLog, JobAttempt, Target
from integration.mail_fixtures import uncertain_mail
from integration.support import IntegrationCase


class ActualMailRecoveryCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = uncertain_mail(self)
        self.route = f"/api/mail-deliveries/{self.selected.delivery.id}"
        self.headers = {"X-CSRF-Token": self.selected.preview.admin_csrf}

    def check(self):
        return self.selected.preview.admin_client.post(self.route + "/check", json={}, headers=self.headers)

    def resume(self, token, confirmed=True):
        return self.selected.preview.admin_client.post(
            self.route + "/resume", json={"resume_token": token, "confirmed_unsent": confirmed}, headers=self.headers
        )

    def test_actual_check_and_explicit_resume_reuse_draft_and_preserve_failed_attempt(self):
        selected = self.selected
        checked = self.check()
        self.assertEqual((checked.status_code, checked.json["state"], checked.json["can_resume"]), (200, "DRAFT", True))
        draft = selected.delivery.provider_draft_id
        self.assertEqual(self.resume(checked.json["resume_token"], False).status_code, 400)
        self.assertEqual(self.resume("tampered").status_code, 409)
        resumed = self.resume(checked.json["resume_token"])
        self.assertEqual((resumed.status_code, resumed.json["state"]), (200, "RESUMED"))
        self.assertEqual((selected.delivery.status, selected.job.status, selected.job.attempts), ("PREPARED", "PENDING", 0))
        self.assertEqual(database.session.query(JobAttempt).filter_by(job_id=selected.job.id).one().result, "FAILED")
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_RESUME_CONFIRMED").count(), 1)
        self.assertEqual(selected.provider.sent_attempts, [])
        deliver_mail(selected.payload)
        self.assertEqual((selected.delivery.status, selected.provider.sent_attempts), ("SENT", [draft]))
        self.assertEqual(len(selected.provider.created), 1)

    def test_revoked_consent_invalidates_previously_checked_resume(self):
        selected = self.selected
        token = self.check().json["resume_token"]
        target = database.session.get(Target, selected.customer.target_id)
        target.email_approved = False
        database.session.commit()
        self.assertEqual(self.resume(token).status_code, 409)
        checked = self.check()
        self.assertEqual((checked.status_code, checked.json["state"], checked.json["can_resume"]), (200, "CONTEXT_CHANGED", False))
        self.assertIsNone(checked.json["resume_token"])
        self.assertEqual(selected.delivery.status, "UNCERTAIN")
        self.assertEqual(selected.provider.sent_attempts, [])

    def test_changed_missing_and_ambiguous_receipts_never_offer_resumption(self):
        selected = self.selected
        draft = selected.delivery.provider_draft_id
        original = selected.provider.draft_rows[draft]
        selected.provider.draft_rows[draft] = original.replace(b"To: own@example.invalid", b"To: other@example.invalid")
        checked = self.check()
        self.assertEqual((checked.status_code, checked.json["state"], checked.json["can_resume"]), (200, "CHANGED", False))
        del selected.provider.draft_rows[draft]
        checked = self.check()
        self.assertEqual((checked.status_code, checked.json["state"], checked.json["can_resume"]), (200, "MISSING", False))
        selected.provider.draft_rows[draft] = original
        with patch.object(selected.provider, "sent", side_effect=MailDeliveryUncertain("Own ambiguous provider match")):
            checked = self.check()
        self.assertEqual((checked.status_code, checked.json["state"], checked.json["can_resume"]), (200, "CHANGED", False))
        self.assertEqual(selected.provider.sent_attempts, [])

    def test_actual_reconciliation_marks_matching_sent_message_without_resending(self):
        selected = self.selected
        selected.provider.send_draft(selected.delivery.provider_draft_id)
        checked = self.check()
        self.assertEqual((checked.status_code, checked.json["state"]), (200, "SENT"))
        self.assertEqual((selected.delivery.status, selected.job.status), ("SENT", "DONE"))
        self.assertEqual(len(selected.provider.sent_attempts), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_SENT").count(), 1)
        self.assertEqual(self.check().json["state"], "SENT")
        self.assertEqual(len(selected.provider.sent_attempts), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_SENT").count(), 1)

    def test_portal_freelancer_and_active_worker_cannot_resume_delivery(self):
        self.assertEqual(self.client.post(self.route + "/check", json={}).status_code, 401)
        freelancer = self.application.test_client()
        login = freelancer.post("/api/login", json={"username": "own-integration-freelancer", "password": "Own-Freelancer-Password!"})
        self.assertEqual(login.status_code, 200)
        self.assertEqual(freelancer.post(self.route + "/check", json={}, headers={"X-CSRF-Token": login.json["csrf_token"]}).status_code, 403)
        self.selected.job.status = "RUNNING"
        self.selected.job.lease_until = datetime.now(UTC) + timedelta(minutes=1)
        database.session.commit()
        self.assertEqual(self.check().status_code, 409)
        self.assertEqual(self.selected.provider.sent_attempts, [])
