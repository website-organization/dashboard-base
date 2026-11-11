import threading
from datetime import UTC, datetime, timedelta

from flask import g

from app.database import database
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.job_history import requeue_job
from app.models import AuditLog, Job, JobAttempt, JobLog
from app.worker import process_once
from integration.support import IntegrationCase
from integration.worker_fixtures import WorkerCase


class ActualEmptyWorkerCases(IntegrationCase):
    def test_actual_empty_queue_returns_false_without_creating_jobs_or_renewal_threads(self):
        before = set(threading.enumerate())
        self.assertFalse(process_once(self.application))
        self.assertEqual(database.session.query(Job).count(), 0)
        self.assertEqual(set(threading.enumerate()), before)


class ActualWorkerCases(WorkerCase):
    def test_actual_worker_dispatches_claimed_payload_and_commits_success_with_scoped_context_cleanup(self):
        def operation(payload):
            self.assertEqual(payload, self.payload)
            self.assertEqual(g.job_envelope["id"], self.identifier)
            database.session.add(AuditLog(action="OWN_WORKER_HANDLER", entity=str(self.identifier)))
            database.session.commit()

        before = set(threading.enumerate())
        with self.handler(operation):
            self.assertTrue(process_once(self.application))
        self.assertEqual((self.record().status, self.record().lease_token), ("DONE", None))
        self.assertEqual(database.session.query(JobAttempt).one().result, "DONE")
        self.assertEqual(database.session.query(AuditLog).filter_by(action="OWN_WORKER_HANDLER").count(), 1)
        self.assertNotIn("job_envelope", g)
        self.assertEqual(set(threading.enumerate()), before)

    def test_actual_worker_rolls_back_incomplete_handler_changes_and_preserves_retryable_error_type(self):
        def operation(payload):
            database.session.add(AuditLog(action="OWN_UNCOMMITTED_HANDLER", entity="own"))
            raise RuntimeError("Own private provider diagnostic")

        before = datetime.now(UTC)
        with self.handler(operation):
            self.assertTrue(process_once(self.application))
        job = self.record()
        self.assertEqual((job.status, job.last_error, job.wait_reason), ("PENDING", "RuntimeError", "RuntimeError"))
        self.assertGreaterEqual(job.available_at, before + timedelta(seconds=4))
        self.assertEqual(database.session.query(JobAttempt).one().result, "FAILED")
        self.assertEqual(database.session.query(AuditLog).count(), 0)
        self.assertFalse(any("private" in row.event for row in database.session.query(JobLog)))

    def test_actual_worker_marks_required_action_terminal_and_unknown_handler_retryable(self):
        def required(payload):
            raise JobActionRequired("Own required action")

        with self.handler(required):
            self.assertTrue(process_once(self.application))
        self.assertEqual((self.record().status, self.record().last_error), ("FAILED", "JobActionRequired"))
        requeue_job(database.session.get(Job, self.identifier))
        database.session.commit()
        from app.workflows import handlers

        with self.handler(required):
            handlers.pop("WEBSITE_HEALTH")
            self.assertTrue(process_once(self.application))
        self.assertEqual((self.record().status, self.record().last_error), ("PENDING", "IntegrationUnavailable"))
        self.assertEqual([row.result for row in database.session.query(JobAttempt).order_by(JobAttempt.number)], ["FAILED", "FAILED"])

    def test_actual_worker_defers_without_spending_attempt_and_records_distinct_deferred_history(self):
        def operation(payload):
            raise JobDeferred("HEALTH_BUSY", delay=7)

        before = datetime.now(UTC)
        with self.handler(operation):
            self.assertTrue(process_once(self.application))
        job = self.record()
        self.assertEqual((job.status, job.attempts, job.wait_reason, job.last_error), ("PENDING", 0, "HEALTH_BUSY", None))
        self.assertGreaterEqual(job.available_at, before + timedelta(seconds=7))
        self.assertEqual(
            (database.session.query(JobAttempt).one().result, database.session.query(JobAttempt).one().error), ("DEFERRED", "HEALTH_BUSY")
        )

    def test_actual_worker_cannot_finish_after_handler_loses_claimed_lease(self):
        def operation(payload):
            database.session.get(Job, self.identifier).lease_token = "f" * 32
            database.session.commit()

        with self.handler(operation):
            self.assertTrue(process_once(self.application))
        self.assertEqual((self.record().status, self.record().lease_token), ("RUNNING", "f" * 32))
        self.assertEqual(database.session.query(JobAttempt).one().result, "RUNNING")

    def test_actual_worker_interrupt_stops_and_joins_only_own_renewal_thread_and_preserves_recoverable_claim(self):
        def operation(payload):
            raise KeyboardInterrupt()

        before = set(threading.enumerate())
        with self.handler(operation), self.assertRaises(KeyboardInterrupt):
            process_once(self.application)
        self.assertEqual(set(threading.enumerate()), before)
        self.assertNotIn("job_envelope", g)
        self.assertEqual(self.record().status, "RUNNING")
