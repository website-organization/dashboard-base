import threading
import unittest
from concurrent.futures import Future
from contextlib import ExitStack
from unittest.mock import patch

from flask import Flask, current_app, has_app_context

from app.worker import start_worker

schedulers = {
    "health": ("app.website_health_schedule.schedule_website_health", "WEBSITE_STORAGE_DIRECTORY", 60),
    "mock": ("app.mock_run_schedule.schedule_mock_recovery", "MOCK_BROWSER_REQUESTS", 30),
    "hosting": ("app.hosting_schedule.schedule_hosting_sync", "WEBSITE_HOSTING_DIRECTORY", 60),
    "demo": ("app.demo_schedule.schedule_demo_windows", "WEBSITE_STORAGE_DIRECTORY", 60),
    "cleanup": ("app.demo_cleanup_schedule.schedule_demo_cleanup", "WEBSITE_STORAGE_DIRECTORY", 60),
    "bank": ("app.bank_schedule.schedule_bank_sync", "BANK_CONFIG_FILE", 60),
    "mail": ("app.mail_schedule.schedule_mail_sync", "GMAIL_CREDENTIALS_FILE", 60),
}


class WorkerBootstrapCases(unittest.TestCase):
    def exercise(self, enabled, times=(100,), failure=None):
        application = Flask("own-worker-bootstrap")
        application.config.update(dict.fromkeys({entry[1] for entry in schedulers.values()}, None))
        application.config.update({name: "own-isolated-test-path" for name in enabled})
        calls, threads, rounds = [], [], []
        clock = [times[0]]
        original_thread = threading.Thread

        def spawn(*args, **kwargs):
            thread = original_thread(*args, **kwargs)
            threads.append(thread)
            return thread

        def process(app):
            rounds.append(app is application)
            if len(rounds) >= len(times):
                raise SystemExit()
            clock[0] = times[len(rounds)]
            return True

        def submit(function):
            future = Future()
            try:
                future.set_result(function())
            except BaseException as error:
                future.set_exception(error)
            return future

        def schedule(name):
            calls.append((name, clock[0], has_app_context(), current_app.name if has_app_context() else None, threading.get_ident()))
            if name == failure and sum(value[0] == name for value in calls) == 1:
                raise RuntimeError("Own controlled scheduler failure")

        with ExitStack() as stack:
            executor = stack.enter_context(patch("app.job_worker_pool.ThreadPoolExecutor"))
            executor.return_value.__enter__.return_value.submit.side_effect = submit
            sampler = stack.enter_context(patch("app.hosting_sampler.start_hosting_sampler"))
            cleanup = stack.enter_context(patch("app.job_cleanup.start_job_cleanup"))
            stack.enter_context(patch("app.worker.threading.Thread", side_effect=spawn))
            stack.enter_context(patch("app.worker.time.monotonic", side_effect=lambda: clock[0]))
            stack.enter_context(patch("app.worker.process_once", side_effect=process))
            for name, (path, _, _) in schedulers.items():
                stack.enter_context(patch(path, side_effect=lambda name=name: schedule(name)))
            start_worker(application, concurrency=1)
            sampler.assert_called_once_with(application)
            cleanup.assert_called_once_with(application)
            self.assertEqual(len(threads), 1)
            threads[0].join(timeout=5)
            self.assertFalse(threads[0].is_alive(), "Own bootstrap thread did not terminate")
        self.assertTrue(threads[0].daemon)
        self.assertEqual(threads[0].name, "persistent-job-worker")
        self.assertTrue(all(rounds))
        self.assertEqual(len(rounds), len(times))
        self.assertTrue(
            all(context and name == application.name and identifier != threading.get_ident() for _, _, context, name, identifier in calls)
        )
        return calls

    def test_worker_bootstrap_without_service_configuration_starts_only_own_job_loop(self):
        self.assertEqual(self.exercise([]), [])

    def test_worker_bootstrap_schedules_all_configured_services_in_their_own_application_context(self):
        calls = self.exercise({entry[1] for entry in schedulers.values()})
        self.assertEqual([entry[0] for entry in calls], list(schedulers))

    def test_worker_bootstrap_scheduler_failure_uses_exact_backoff_without_stalling_other_job_processing(self):
        for name in ["health", "mock", "hosting", "demo", "bank", "mail"]:
            _, configuration, delay = schedulers[name]
            with self.subTest(service=name, delay=delay):
                calls = self.exercise([configuration], times=[100, 100 + delay - 0.001, 100 + delay], failure=name)
                self.assertEqual([when for service, when, *_ in calls if service == name], [100, 100 + delay])
