import threading
import unittest
from unittest.mock import patch

from flask import Flask, current_app, has_app_context

from app.hosting_sampler import sample_hosting, start_hosting_sampler


class HostingSamplerCases(unittest.TestCase):
    def test_unconfigured_sampler_creates_no_thread_and_never_reads_hosting_files(self):
        application = Flask("own-disabled-hosting-sampler")
        with patch("app.hosting_sampler.threading.Thread") as spawn, patch("app.hosting_refresh.refresh_hosting_measurements") as refresh:
            self.assertIsNone(start_hosting_sampler(application))
            spawn.assert_not_called()
            refresh.assert_not_called()

    def test_sampling_uses_own_application_context_and_releases_it_after_collector_failure(self):
        application = Flask("own-hosting-sampling-context")

        def fail():
            self.assertTrue(has_app_context())
            self.assertEqual(current_app.name, application.name)
            raise RuntimeError("Own controlled database failure")

        with patch("app.hosting_refresh.refresh_hosting_measurements", side_effect=fail), self.assertRaises(RuntimeError):
            sample_hosting(application)
        self.assertFalse(has_app_context())

    def test_sampler_runs_on_distinct_daemon_thread_and_retries_after_error_without_private_diagnostics(self):
        application = Flask("own-configured-hosting-sampler")
        application.config["WEBSITE_HOSTING_DIRECTORY"] = "own-isolated-hosting-path"
        calls, waits = [], []

        class ControlledClock(threading.Event):
            def wait(self, timeout=None):
                waits.append(timeout)
                if len(waits) == 2:
                    self.set()
                return self.is_set()

        def collect():
            calls.append((threading.get_ident(), current_app.name, has_app_context()))
            if len(calls) == 1:
                raise RuntimeError("own-private-diagnostic-must-not-leak")

        stopped = ControlledClock()
        with patch("app.hosting_refresh.refresh_hosting_measurements", side_effect=collect), self.assertLogs("app.hosting_sampler") as logs:
            thread = start_hosting_sampler(application, stopped)
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
        self.assertTrue(thread.daemon)
        self.assertEqual(thread.name, "hosting-measurement-sampler")
        self.assertEqual(waits, [30, 30])
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(identifier != threading.get_ident() and name == application.name and context for identifier, name, context in calls))
        self.assertIn("RuntimeError", logs.output[0])
        self.assertNotIn("own-private", " ".join(logs.output))
        self.assertFalse(has_app_context())
