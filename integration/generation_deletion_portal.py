from datetime import UTC, datetime
from unittest.mock import patch

from sqlalchemy import select

from app.database import database
from app.job_deletion import delete_generation_job, delete_requested_jobs
from app.models import Job, Mailbox, MailReceipt, PortalRequest, PortalUpload, UpdateRequest, WebsiteBuild
from integration.generation_deletion_fixtures import GenerationDeletionCase


class GenerationDeletionPortalCases(GenerationDeletionCase):
    def test_portal_uploads_are_deleted_and_other_requests_and_mail_receipts_survive_retry(self):
        build, job, directory, _ = self.change()
        with self.repository.locked() as repository:
            commit = repository.command("rev-parse", "HEAD")
        build_id, job_id, update_id = build.id, job.id, build.update_request_id
        portal = PortalRequest(
            customer_id=self.owner.id, update_request_id=update_id, request_key="deleted", prompt="Own change", content_sha256="a" * 64
        )
        database.session.add(portal)
        database.session.flush()
        portal_id = portal.id
        upload = PortalUpload(request_id=portal.id, filename="own.png", content_type="image/png", sha256="b" * 64, content=b"own upload")
        other_update = UpdateRequest(customer_id=self.owner.id, message_id="own-retained-request", content="Own retained request")
        database.session.add_all([upload, other_update, Mailbox(account="own@example.test", history_id="1", activated_at=datetime.now(UTC))])
        database.session.flush()
        upload_id, other_update_id = upload.id, other_update.id
        reply = PortalRequest(
            customer_id=self.owner.id,
            update_request_id=other_update.id,
            request_key="retained",
            prompt="Own retained reply",
            content_sha256="c" * 64,
            reply_to_id=portal.id,
        )
        receipt = MailReceipt(
            account="own@example.test", provider_id="own-receipt", customer_id=self.owner.id, update_request_id=update_id, status="ACCEPTED"
        )
        database.session.add_all([reply, receipt])
        database.session.commit()
        reply_id, receipt_id = reply.id, receipt.id
        self.request_deletion(job)
        with patch("app.job_deletion.delete_generation_records", side_effect=OSError("Interrupted after file cleanup")):
            delete_requested_jobs()
        database.session.refresh(job)
        self.assertEqual(job.wait_reason, "DELETE_FAILED")
        self.assertFalse(directory.exists())
        self.request_deletion(job)
        delete_generation_job(job_id)
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        self.assertIsNone(database.session.get(Job, job_id))
        self.assertIsNone(database.session.get(UpdateRequest, update_id))
        self.assertIsNone(database.session.scalar(select(PortalRequest.id).where(PortalRequest.id == portal_id)))
        self.assertIsNone(database.session.scalar(select(PortalUpload.id).where(PortalUpload.id == upload_id)))
        database.session.expire_all()
        self.assertIsNone(database.session.get(PortalRequest, reply_id).reply_to_id)
        self.assertEqual(database.session.get(PortalRequest, reply_id).update_request_id, other_update_id)
        self.assertIsNotNone(database.session.get(UpdateRequest, other_update_id))
        self.assertIsNone(database.session.get(MailReceipt, receipt_id).update_request_id)
        self.assertEqual(database.session.get(MailReceipt, receipt_id).provider_id, "own-receipt")
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), commit)
