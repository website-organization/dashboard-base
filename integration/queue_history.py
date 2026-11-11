from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

from sqlalchemy import select

from app.database import database
from app.job_action_required import JobActionRequired
from app.job_history import cancel_job, end_attempt, requeue_job
from app.models import AuditLog, Job, JobAttempt, JobLog
from app.queue import claim, enqueue, finish
from integration.fixtures import actors
from integration.support import IntegrationCase


class ActualQueueHistoryCases(IntegrationCase):
    def test_cancel_and_requeue_keep_cancelled_attempt_and_start_new_number(self):
        identifier = enqueue("WEBSITE_HEALTH", "own-cancel", {})
        database.session.commit()
        envelope = claim()
        job = database.session.get(Job, identifier)
        cancel_job(job, "OWN_CANCELLED")
        database.session.commit()
        self.assertEqual((job.status, job.lease_token), ("CANCELLED", None))
        self.assertEqual(database.session.query(JobAttempt).one().result, "CANCELLED")
        finish(envelope)
        self.assertEqual(database.session.get(Job, identifier).status, "CANCELLED")
        requeue_job(job)
        database.session.commit()
        finish(claim())
        attempts = database.session.scalars(select(JobAttempt).order_by(JobAttempt.number)).all()
        self.assertEqual([(item.number, item.result) for item in attempts], [(1, "CANCELLED"), (2, "DONE")])
        self.assertEqual(attempts[0].error, "OWN_CANCELLED")

    def test_legacy_attempt_uses_real_completion_and_preserves_unknown_history(self):
        started = datetime.now(UTC) - timedelta(minutes=2)
        job = Job(kind="WEBSITE_HEALTH", deduplication_key="own-legacy", payload={}, status="DONE", run_sequence=1)
        database.session.add(job)
        database.session.flush()
        record = JobAttempt(job_id=job.id, number=1, started_at=started, result="RUNNING", legacy=True)
        database.session.add_all(
            [
                record,
                JobLog(job_id=job.id, event="STARTED:1", created_at=started),
                JobLog(job_id=job.id, event="PENDING:OwnFailure", created_at=started + timedelta(seconds=10)),
            ]
        )
        database.session.flush()
        end_attempt(job, "DONE")
        self.assertEqual((record.result, record.error, record.ended_at), ("FAILED", "OwnFailure", started + timedelta(seconds=10)))
        record.result, record.ended_at, record.error = "RUNNING", None, None
        database.session.query(JobLog).delete()
        database.session.flush()
        end_attempt(job, "DONE")
        self.assertEqual((record.result, record.ended_at), ("UNKNOWN", None))

    def test_parallel_actual_admin_retries_create_only_one_requeue_audit(self):
        admin, _ = actors()
        username = admin.username
        identifier = enqueue("WEBSITE_HEALTH", "own-retry-race", {})
        database.session.commit()
        finish(claim(), JobActionRequired("Own action"))
        barrier = Barrier(2)

        def retry():
            with self.application.test_client() as client:
                login = client.post("/api/login", json={"username": username, "password": "Own-Integration-Password!"})
                self.assertEqual(login.status_code, 200)
                barrier.wait(timeout=10)
                return client.post(f"/api/jobs/{identifier}/retry", headers={"X-CSRF-Token": login.json["csrf_token"]}).status_code

        database.session.remove()
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(retry) for _ in range(2)]
            responses = [future.result(timeout=20) for future in futures]
        self.assertEqual(sorted(responses), [200, 409])
        job = database.session.get(Job, identifier)
        self.assertEqual((job.status, job.attempts, job.run_sequence), ("PENDING", 0, 1))
        self.assertEqual(database.session.query(JobLog).filter_by(event="RETRY_REQUESTED").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="RETRY_JOB").count(), 1)
        self.assertEqual(database.session.query(JobAttempt).one().result, "FAILED")
