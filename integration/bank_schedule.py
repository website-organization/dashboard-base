from datetime import timedelta
from unittest.mock import patch

from app.bank_schedule import schedule_bank_sync
from app.database import database
from app.models import Job, JobAttempt
from integration.bank_sync_fixtures import BankSyncCase


class ActualBankScheduleCases(BankSyncCase):
    def setUp(self):
        super().setUp()
        boundary = patch("app.bank_schedule.datetime")
        boundary.start().now.return_value = self.now
        self.addCleanup(boundary.stop)

    def test_actual_bank_schedule_is_account_scoped_and_deduplicates_without_touching_active_job(self):
        schedule_bank_sync()
        jobs = database.session.query(Job).filter(Job.id != self.job_id).all()
        self.assertEqual(len(jobs), 1)
        job = jobs[0]
        self.assertEqual((job.kind, job.payload), ("BANK_SYNC", self.payload))
        identifier = job.id
        schedule_bank_sync()
        self.assertEqual(database.session.query(Job).count(), 2)
        self.assertEqual(database.session.get(Job, identifier).status, "PENDING")
        self.assertEqual(database.session.get(Job, self.job_id).lease_token, self.envelope["token"])

    def test_actual_bank_schedule_requeues_only_completed_due_jobs_and_preserves_previous_attempt(self):
        schedule_bank_sync()
        job = database.session.query(Job).filter(Job.id != self.job_id).one()
        job.run_sequence = 1
        database.session.add(JobAttempt(job_id=job.id, number=1, result="DONE", started_at=self.now, ended_at=self.now))
        for status, difference, expected in [
            ("DONE", 1, "DONE"),
            ("DONE", 0, "PENDING"),
            ("DONE", -1, "PENDING"),
            ("FAILED", -1, "FAILED"),
            ("CANCELLED", -1, "CANCELLED"),
            ("RUNNING", -1, "RUNNING"),
        ]:
            job.status, job.available_at = status, self.now + timedelta(microseconds=difference)
            job.last_error = "Own previous error"
            database.session.commit()
            with self.subTest(status=status, difference=difference):
                schedule_bank_sync()
                self.assertEqual(job.status, expected)
                self.assertEqual(database.session.query(JobAttempt).filter_by(job_id=job.id, number=1).one().result, "DONE")
                if expected == "PENDING":
                    self.assertIsNone(job.last_error)
                    self.assertEqual(job.attempts, 0)
                else:
                    self.assertEqual(job.last_error, "Own previous error")
