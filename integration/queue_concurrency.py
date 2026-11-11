import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.build_progress import BuildAlreadyRunning, build_lock
from app.database import database
from app.models import Job, JobAttempt
from app.queue import claim, enqueue, finish
from integration.support import IntegrationCase


class ActualQueueConcurrencyCases(IntegrationCase):
    def test_claim_skips_row_locked_by_another_postgresql_connection(self):
        first = enqueue("WEBSITE_HEALTH", "own-first", {})
        second = enqueue("WEBSITE_HEALTH", "own-second", {})
        database.session.commit()
        with database.engine.connect() as connection:
            transaction = connection.begin()
            try:
                self.assertEqual(connection.scalar(select(Job.id).where(Job.id == first).with_for_update()), first)
                envelope = claim()
                self.assertEqual(envelope["id"], second)
                finish(envelope)
                self.assertIsNone(claim())
            finally:
                transaction.rollback()
        self.assertEqual(claim()["id"], first)

    def test_exhausted_expired_attempt_is_terminal_and_does_not_hold_next_job(self):
        expired = datetime.now(UTC) - timedelta(seconds=1)
        job = Job(
            kind="WEBSITE_HEALTH",
            deduplication_key="own-expired",
            payload={},
            status="RUNNING",
            attempts=5,
            run_sequence=5,
            lease_token="a" * 32,
            lease_until=expired,
            started_at=expired - timedelta(minutes=1),
        )
        database.session.add(job)
        database.session.flush()
        database.session.add(JobAttempt(job_id=job.id, number=5, started_at=job.started_at, result="RUNNING"))
        following = enqueue("WEBSITE_HEALTH", "own-following", {})
        database.session.commit()
        self.assertIsNone(claim())
        database.session.refresh(job)
        self.assertEqual((job.status, job.last_error, job.lease_token), ("FAILED", "Versuchslimit nach abgelaufener Lease", None))
        self.assertIsNotNone(job.finished_at)
        self.assertEqual(database.session.query(JobAttempt).one().result, "INTERRUPTED")
        self.assertEqual(claim()["id"], following)

    def test_build_advisory_lock_conflicts_and_releases_after_failure(self):
        identifier = 1073741824 + secrets.randbelow(1073741823)
        with self.assertRaisesRegex(ValueError, "Own failure"), build_lock(identifier):
            with self.assertRaises(BuildAlreadyRunning), build_lock(identifier):
                self.fail("Second connection entered an exclusive build lock")
            with build_lock(identifier - 1):
                self.assertIsNone(claim())
            raise ValueError("Own failure")
        with build_lock(identifier):
            self.assertIsNone(claim())
