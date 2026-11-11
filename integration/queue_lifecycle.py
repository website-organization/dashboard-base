from datetime import UTC, datetime, timedelta

from flask import g

from app.build_progress import JobLeaseLost, check_job_lease
from app.database import database
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.job_history import requeue_job
from app.models import Job, JobAttempt, JobLog
from app.queue import claim, defer_job, enqueue, finish, heartbeat
from integration.support import IntegrationCase


class ActualQueueLifecycleCases(IntegrationCase):
    def enqueue(self, key="own-job"):
        identifier = enqueue("WEBSITE_HEALTH", key, {"slug": "own-isolated-site"})
        database.session.commit()
        return identifier

    def test_enqueue_deduplicates_without_replacing_payload_or_kind(self):
        identifier = self.enqueue()
        self.assertEqual(enqueue("BUILD", "own-job", {"build_id": 99}), identifier)
        database.session.commit()
        job = database.session.get(Job, identifier)
        self.assertEqual((job.kind, job.payload), ("WEBSITE_HEALTH", {"slug": "own-isolated-site"}))
        self.assertEqual(database.session.query(Job).count(), 1)
        with self.assertRaises(ValueError):
            enqueue("NOT_A_JOB", "other", {})
        self.assertEqual(database.session.query(Job).count(), 1)

    def test_successful_attempt_heartbeat_and_repeated_finish(self):
        identifier = self.enqueue()
        envelope = claim()
        self.assertEqual(envelope["id"], identifier)
        job = database.session.get(Job, identifier)
        self.assertEqual((job.status, job.attempts, job.run_sequence), ("RUNNING", 1, 1))
        self.assertEqual(len(envelope["token"]), 32)
        self.assertTrue(heartbeat(envelope))
        self.assertGreater(database.session.get(Job, identifier).lease_until, datetime.now(UTC))
        finish(envelope)
        job = database.session.get(Job, identifier)
        self.assertEqual((job.status, job.lease_token, job.lease_until), ("DONE", None, None))
        attempt = database.session.query(JobAttempt).one()
        self.assertEqual((attempt.result, attempt.error), ("DONE", None))
        self.assertGreaterEqual(attempt.ended_at, attempt.started_at)
        self.assertIsNotNone(job.finished_at)
        logs = database.session.query(JobLog).count()
        finish(envelope)
        self.assertEqual(database.session.query(JobLog).count(), logs)
        self.assertFalse(heartbeat(envelope))
        self.assertIsNone(claim())

    def test_failure_backoff_and_manual_retry_preserve_attempt_history(self):
        identifier = self.enqueue()
        envelope = claim()
        before = datetime.now(UTC)
        finish(envelope, ValueError("Own isolated failure"))
        job = database.session.get(Job, identifier)
        self.assertEqual((job.status, job.wait_reason, job.last_error), ("PENDING", "ValueError", "ValueError"))
        self.assertGreaterEqual(job.available_at, before + timedelta(seconds=4))
        self.assertIsNone(claim())
        requeue_job(job)
        database.session.commit()
        envelope = claim()
        self.assertEqual(envelope["id"], identifier)
        finish(envelope)
        attempts = database.session.query(JobAttempt).order_by(JobAttempt.number).all()
        self.assertEqual([(item.number, item.result) for item in attempts], [(1, "FAILED"), (2, "DONE")])
        self.assertTrue(all(item.ended_at is not None for item in attempts))

    def test_action_required_error_does_not_automatically_retry(self):
        identifier = self.enqueue()
        envelope = claim()
        finish(envelope, JobActionRequired("Own action required"))
        job = database.session.get(Job, identifier)
        self.assertEqual((job.status, job.last_error, job.attempts), ("FAILED", "JobActionRequired", 1))
        self.assertIsNotNone(job.finished_at)
        self.assertIsNone(claim())

    def test_expired_lease_rotates_token_and_fences_old_worker(self):
        identifier = self.enqueue()
        old = claim()
        job = database.session.get(Job, identifier)
        job.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        current = claim()
        self.assertEqual(current["id"], identifier)
        self.assertNotEqual(old["token"], current["token"])
        self.assertFalse(heartbeat(old))
        finish(old)
        self.assertEqual(database.session.get(Job, identifier).status, "RUNNING")
        with self.application.test_request_context():
            g.job_envelope = old
            with self.assertRaises(JobLeaseLost):
                check_job_lease(lock=True)
            database.session.rollback()
            g.job_envelope = current
            check_job_lease(lock=True)
        database.session.rollback()
        finish(current)
        attempts = database.session.query(JobAttempt).order_by(JobAttempt.number).all()
        self.assertEqual([(item.result, item.error) for item in attempts], [("INTERRUPTED", "LEASE_EXPIRED"), ("DONE", None)])

    def test_deferral_preserves_history_without_consuming_retry_budget(self):
        identifier = self.enqueue()
        envelope = claim()
        before = datetime.now(UTC)
        defer_job(envelope, JobDeferred("UPDATE_BUSY", delay=30))
        job = database.session.get(Job, identifier)
        self.assertEqual((job.status, job.attempts, job.wait_reason, job.last_error), ("PENDING", 0, "UPDATE_BUSY", None))
        self.assertGreaterEqual(job.available_at, before + timedelta(seconds=30))
        self.assertIsNone(job.finished_at)
        self.assertIsNone(job.lease_token)
        self.assertEqual(database.session.query(JobAttempt).one().result, "DEFERRED")
        self.assertIsNone(claim())
        job.available_at = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        next_envelope = claim()
        self.assertEqual(next_envelope["id"], identifier)
        finish(next_envelope)
        attempts = database.session.query(JobAttempt).order_by(JobAttempt.number).all()
        self.assertEqual([item.result for item in attempts], ["DEFERRED", "DONE"])
