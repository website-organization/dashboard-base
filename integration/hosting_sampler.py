import threading
import time
from datetime import datetime
from unittest.mock import patch

from app.database import database
from app.hosting_refresh import refresh_hosting_measurements
from app.hosting_sampler import sample_hosting, start_hosting_sampler
from app.models import HostingSample, Job, JobAttempt
from app.queue import enqueue
from app.worker import process_once
from app.workflows import handlers
from integration.collector_fixtures import HostingCollectorCase


class ActualIndependentHostingSamplerCases(HostingCollectorCase):
    def test_actual_measurement_ingestion_continues_while_real_claimed_build_handler_is_blocked(self):
        self.refresh()
        current = self.advanced()
        self.write(current)
        self.application.config["WEBSITE_HOSTING_DIRECTORY"] = str(self.root)
        identifier = enqueue("BUILD", "own-blocked-build-for-hosting-sampler", {})
        database.session.commit()
        entered, release, stopped = threading.Event(), threading.Event(), threading.Event()

        def blocked(payload):
            self.assertEqual(payload, {})
            entered.set()
            if not release.wait(10):
                raise AssertionError("Own controlled build boundary was not released")

        worker = threading.Thread(target=process_once, args=(self.application,))
        sampler = None
        with patch.dict(handlers, {"BUILD": blocked}):
            try:
                worker.start()
                self.assertTrue(entered.wait(5))
                sampler = start_hosting_sampler(self.application, stopped)
                deadline = time.monotonic() + 5
                while database.session.query(HostingSample).count() != 2:
                    database.session.rollback()
                    if time.monotonic() >= deadline:
                        self.fail("Actual hosting sampler was blocked by the running build")
                    stopped.wait(0.01)
                stopped.set()
                sampler.join(timeout=5)
                database.session.expire_all()
                job = database.session.get(Job, identifier)
                self.assertEqual((job.status, job.attempts), ("RUNNING", 1))
                self.assertIsNotNone(job.lease_token)
                self.assertEqual(database.session.query(JobAttempt).one().result, "RUNNING")
                self.assertEqual(self.server.measured_at, datetime.fromisoformat(current["observed_at"]))
                self.assertEqual(self.server.measurement["network_rates"], {"rx_bytes_per_second": 100, "tx_bytes_per_second": 200})
                self.assertAlmostEqual(self.server.measurement["resource_rates"]["busy"], 0.2)
                self.assertFalse(release.is_set())
                database.session.rollback()
            finally:
                stopped.set()
                release.set()
                if sampler:
                    sampler.join(timeout=5)
                worker.join(timeout=5)
        self.assertFalse(worker.is_alive())
        self.assertFalse(sampler.is_alive())
        database.session.expire_all()
        self.assertEqual(database.session.get(Job, identifier).status, "DONE")
        self.assertEqual(database.session.query(JobAttempt).one().result, "DONE")

    def test_actual_parallel_sampler_and_existing_manual_refresh_keep_unique_consistent_measurement(self):
        self.refresh()
        self.write(self.advanced())
        barrier, errors = threading.Barrier(3), []

        def collect(independent):
            try:
                barrier.wait(timeout=5)
                if independent:
                    sample_hosting(self.application)
                else:
                    with self.application.app_context():
                        refresh_hosting_measurements()
            except BaseException as error:
                errors.append(type(error).__name__)

        workers = [threading.Thread(target=collect, args=(independent,)) for independent in [False, True]]
        for worker in workers:
            worker.start()
        try:
            barrier.wait(timeout=5)
        finally:
            for worker in workers:
                worker.join(timeout=5)
        self.assertFalse(any(worker.is_alive() for worker in workers))
        self.assertEqual(errors, [])
        database.session.expire_all()
        self.assertEqual(len(self.samples()), 2)
        self.assertEqual(self.server.measurement["network_rates"], {"rx_bytes_per_second": 100, "tx_bytes_per_second": 200})
        self.assertAlmostEqual(self.server.measurement["resource_rates"]["busy"], 0.2)
        self.assertIsNone(self.server.last_error)
