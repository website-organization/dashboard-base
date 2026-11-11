from datetime import UTC, datetime, timedelta

from flask import g

from app.build_progress import JobLeaseLost
from app.database import database
from app.hosting_schedule import schedule_hosting_sync, sync_hosting
from app.models import HostingAlert, Job, JobAttempt, SystemMail
from app.queue import claim, finish
from integration.collector_fixtures import HostingCollectorCase


class ActualHostingScheduleCases(HostingCollectorCase):
    def test_actual_schedule_is_singleton_and_does_not_reset_running_or_cancelled_work(self):
        schedule_hosting_sync()
        schedule_hosting_sync()
        job = database.session.query(Job).one()
        self.assertEqual((job.kind, job.payload, job.status), ("HOSTING_SYNC", {}, "PENDING"))
        envelope = claim()
        token, started = job.lease_token, job.started_at
        schedule_hosting_sync()
        self.assertEqual((job.status, job.lease_token, job.started_at), ("RUNNING", token, started))
        finish(envelope)
        job.status = "CANCELLED"
        database.session.commit()
        schedule_hosting_sync()
        self.assertEqual(job.status, "CANCELLED")
        self.assertEqual(database.session.query(JobAttempt).count(), 1)

    def test_actual_schedule_requeues_due_terminal_jobs_but_preserves_future_retry_and_history(self):
        schedule_hosting_sync()
        envelope = claim()
        finish(envelope)
        job = database.session.query(Job).one()
        for status in ["DONE", "FAILED"]:
            with self.subTest(status=status):
                job.status, job.last_error = status, "Own previous failure"
                job.available_at = datetime.now(UTC) + timedelta(seconds=60)
                database.session.commit()
                schedule_hosting_sync()
                self.assertEqual((job.status, job.last_error), (status, "Own previous failure"))
                job.available_at = datetime.now(UTC) - timedelta(seconds=1)
                database.session.commit()
                schedule_hosting_sync()
                self.assertEqual((job.status, job.attempts, job.last_error, job.lease_token), ("PENDING", 0, None, None))
        attempt = database.session.query(JobAttempt).one()
        self.assertEqual((attempt.number, attempt.result), (1, "DONE"))

    def test_actual_sync_reads_own_file_records_sample_and_delays_next_attempt(self):
        schedule_hosting_sync()
        g.job_envelope = envelope = claim()
        self.addCleanup(g.pop, "job_envelope", None)
        before = datetime.now(UTC)
        sync_hosting({})
        job = database.session.get(Job, envelope["id"])
        self.assertEqual((job.status, job.lease_token), ("RUNNING", envelope["token"]))
        self.assertGreaterEqual(job.available_at, before + timedelta(seconds=30))
        self.assertLessEqual(job.available_at, datetime.now(UTC) + timedelta(seconds=30))
        self.assertEqual(len(self.samples()), 1)
        self.assertEqual(self.samples()[0].observed_at, datetime.fromisoformat(self.value["observed_at"]))
        self.assertEqual(self.samples()[0].value["website_count"], self.value["website_count"])
        self.assertIsNone(self.server.last_error)
        self.assertFalse(database.session.get(HostingAlert, 1).active)
        self.assertEqual(database.session.query(SystemMail).count(), 0)
        finish(envelope)
        schedule_hosting_sync()
        self.assertEqual(job.status, "DONE")
        self.assertIsNone(claim())

    def test_actual_sync_rejects_wrong_payload_or_lost_lease_before_mutating_samples(self):
        for value in [None, [], {"server": "server1"}, "", True]:
            with self.subTest(payload=value), self.assertRaises(ValueError):
                sync_hosting(value)
        schedule_hosting_sync()
        g.job_envelope = envelope = claim()
        self.addCleanup(g.pop, "job_envelope", None)
        job = database.session.get(Job, envelope["id"])
        job.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        with self.assertRaises(JobLeaseLost):
            sync_hosting({})
        self.assertEqual(len(self.samples()), 0)
        self.assertIsNone(database.session.get(HostingAlert, 1))
