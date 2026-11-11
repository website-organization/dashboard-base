import threading
import time

from app.database import database
from app.models import Job, JobAttempt
from app.worker import process_once
from integration.worker_fixtures import WorkerCase


class ActualWorkerRenewalCases(WorkerCase):
    def test_actual_worker_renews_real_database_lease_from_separate_thread_before_handler_completes(self):
        observations = []

        def operation(payload):
            initial = database.session.get(Job, self.identifier).lease_until
            deadline = time.monotonic() + 27
            waiting = threading.Event()
            while time.monotonic() < deadline:
                database.session.expire_all()
                current = database.session.get(Job, self.identifier).lease_until
                if current > initial:
                    observations.append((initial, current))
                    return
                waiting.wait(0.2)
            self.fail("Actual renewal did not update own database lease within 27 seconds")

        before = set(threading.enumerate())
        with self.handler(operation):
            self.assertTrue(process_once(self.application))
        self.assertEqual(len(observations), 1)
        self.assertGreaterEqual((observations[0][1] - observations[0][0]).total_seconds(), 19)
        self.assertEqual(self.record().status, "DONE")
        self.assertEqual(database.session.query(JobAttempt).one().result, "DONE")
        self.assertEqual(set(threading.enumerate()), before)
