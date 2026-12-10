import secrets
import threading
from time import monotonic
from unittest.mock import patch

from sqlalchemy import select

from app.build_progress import build_lock
from app.database import database
from app.job_worker_pool import maximum_parallel_jobs, run_job_pool
from app.models import Job
from app.queue import enqueue
from app.worker import process_once
from app.workflows import handlers
from integration.support import IntegrationCase


class ParallelWorkerCases(IntegrationCase):
    def test_ten_jobs_run_together_and_eleventh_starts_when_one_slot_is_free(self):
        identifiers = [enqueue("WEBSITE_HEALTH", f"own-parallel-{index}", {"slot": index}) for index in range(11)]
        database.session.commit()
        gates = [threading.Event() for _ in identifiers]
        started = [threading.Event() for _ in identifiers]
        stop = threading.Event()
        guard = threading.Lock()
        active, peak, failures, scheduled = [], [], [], []

        def operation(payload):
            index = payload["slot"]
            with guard:
                active.append(index)
                peak.append(len(active))
            started[index].set()
            try:
                if not gates[index].wait(15):
                    raise RuntimeError("Own parallel handler was not released")
            finally:
                with guard:
                    active.remove(index)

        def schedule():
            scheduled.append(monotonic())
            if stop.is_set():
                raise SystemExit()

        def run():
            try:
                run_job_pool(self.application, process_once, schedule)
            except SystemExit:
                pass
            except BaseException as error:
                failures.append(error)

        runner = threading.Thread(target=run)
        with patch.dict(handlers, {"WEBSITE_HEALTH": operation}):
            runner.start()
            try:
                for event in started[:10]:
                    self.assertTrue(event.wait(8), "Ten independent jobs did not start concurrently")
                self.assertFalse(started[10].is_set(), "An eleventh job exceeded the pool limit")
                database.session.expire_all()
                states = database.session.scalars(select(Job.status).where(Job.id.in_(identifiers))).all()
                self.assertEqual((states.count("RUNNING"), states.count("PENDING")), (10, 1))
                database.session.rollback()
                gates[0].set()
                self.assertTrue(started[10].wait(8), "Waiting job did not use the released slot")
                self.assertEqual(max(peak), maximum_parallel_jobs)
                self.assertGreaterEqual(len(scheduled), 2)
            finally:
                stop.set()
                for event in gates:
                    event.set()
                runner.join(timeout=10)
        self.assertFalse(runner.is_alive())
        self.assertEqual(failures, [])
        database.session.expire_all()
        self.assertEqual(database.session.scalars(select(Job.status).where(Job.id.in_(identifiers))).all(), ["DONE"] * 11)

    def test_jobs_for_a_locked_build_defer_without_failure_and_can_resume_after_release(self):
        identifier = enqueue("WEBSITE_HEALTH", "own-busy-build", {})
        database.session.commit()
        build_id = secrets.randbelow(1000000000) + 1000000000

        def operation(payload):
            with build_lock(build_id):
                pass

        def run():
            with patch.dict(handlers, {"WEBSITE_HEALTH": operation}):
                process_once(self.application)

        with build_lock(build_id):
            runner = threading.Thread(target=run)
            runner.start()
            runner.join(timeout=8)
            self.assertFalse(runner.is_alive())
        database.session.expire_all()
        job = database.session.get(Job, identifier)
        self.assertEqual((job.status, job.wait_reason, job.attempts, job.last_error), ("PENDING", "UPDATE_BUSY", 0, None))
        job.available_at = job.created_at
        database.session.commit()
        run()
        database.session.expire_all()
        self.assertEqual(database.session.get(Job, identifier).status, "DONE")
