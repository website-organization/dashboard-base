from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from flask import g
from sqlalchemy import select

from app.agent_context import AgentRequestError, build_context
from app.build_progress import BuildProgress, JobLeaseLost
from app.database import database
from app.models import AuditLog, Job, WebsiteBuild
from integration.inventory_fixtures import InventoryCase


class BuildLeaseReleaseCases(InventoryCase):
    def setUp(self):
        super().setUp()
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        payload = {"build_id": build.id}
        _, brief = build_context(payload)
        self.progress = SimpleNamespace(payload=payload, build_id=build.id, brief=brief)
        job = Job(
            kind="BUILD",
            payload=payload,
            status="RUNNING",
            deduplication_key="own-lease-release",
            lease_token="own-original-lease",
            lease_until=datetime.now(UTC) + timedelta(minutes=2),
        )
        database.session.add(job)
        database.session.flush()
        self.job_id = job.id
        g.job_envelope = {"id": job.id, "token": job.lease_token}
        database.session.commit()

    def assert_cancellation_is_unblocked(self):
        self.assertFalse(database.session().in_transaction())
        admin_id = self.admin.id
        database.session.rollback()

        def cancel():
            client = self.application.test_client()
            with client.session_transaction() as session:
                session.update(user_id=admin_id, csrf_token="own-cancel-token")
            response = client.post(f"/api/jobs/{self.job_id}/cancel", headers={"X-CSRF-Token": "own-cancel-token"})
            self.assertEqual(response.status_code, 200, response.json)

        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(cancel).result(timeout=3)
        self.assertEqual(database.session.get(Job, self.job_id).status, "CANCELLED")

    def test_invalidated_worker_lease_releases_job_lock_before_waiting_for_other_threads(self):
        job = database.session.get(Job, self.job_id)
        job.status, job.lease_token, job.lease_until = "PENDING", None, None
        database.session.commit()
        with self.assertRaises(JobLeaseLost):
            BuildProgress.verify(self.progress, lock=True)
        self.assert_cancellation_is_unblocked()

    def test_changed_build_context_releases_job_lock_before_propagating_validation_error(self):
        self.progress.brief = {**self.progress.brief, "slug": "own-changed-slug"}
        with self.assertRaises(AgentRequestError):
            BuildProgress.verify(self.progress, lock=True)
        self.assert_cancellation_is_unblocked()

    def test_valid_worker_verification_retains_its_transaction_for_atomic_save(self):
        BuildProgress.verify(self.progress, lock=True)
        self.assertTrue(database.session().in_transaction())
        database.session.rollback()

    def test_read_only_verification_releases_connection_before_model_or_process_wait(self):
        BuildProgress.verify(self.progress)
        self.assertFalse(database.session().in_transaction())

    def test_read_only_verification_does_not_discard_previously_pending_business_writes(self):
        database.session.add(AuditLog(action="OWN_VERIFY_PENDING", entity="own-pending-audit"))
        BuildProgress.verify(self.progress)
        self.assertTrue(database.session().in_transaction())
        self.assertEqual(database.session.query(AuditLog).filter_by(action="OWN_VERIFY_PENDING").count(), 1)
        database.session.rollback()
