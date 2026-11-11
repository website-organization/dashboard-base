import signal
import subprocess

from app.site_health_process import collect_site_health
from app.test_cases.probe_process_fixtures import ProbeProcessCase


class HealthProcessTransportCases(ProbeProcessCase):
    module = "app.site_health_process"

    def setUp(self):
        super().setUp()
        self.response = {"status": 200, "html": True, "location": "", "release": "own", "content_sha256": "a" * 64}
        self.responses = {"http": {**self.response, "status": 308, "location": self.url}, "https": self.response, "https_anonymous": self.response}
        self.result = {"status": "PASSED", "failures": [], "responses": self.responses}
        self.output(self.result)

    def unavailable(self):
        self.assertEqual(collect_site_health(self.url), {"status": "FAILED", "failures": ["CHECK_UNAVAILABLE"], "responses": {}})

    def test_health_child_preserves_complete_result_and_keeps_authorization_only_in_private_child_request(self):
        self.output({**self.result, "responses": {**self.responses, "https_anonymous": {**self.response, "status": 403, "html": False}}})
        self.assertEqual(collect_site_health(self.url, "Health OwnSyntheticValue", anonymous_status=403)["status"], "PASSED")
        self.assert_transport(self.module, {"url": self.url, "authorization": "Health OwnSyntheticValue", "anonymous_status": 403}, 40)
        failure = {
            "status": "FAILED",
            "failures": ["HTTPS_CONTENT_FAILED"],
            "responses": {
                **self.responses,
                "https": {"status": None, "html": False, "location": ""},
                "https_anonymous": {**self.response, "status": 401, "html": False, "content_sha256": None},
            },
        }
        self.output(failure)
        self.assertEqual(collect_site_health(self.url, "Health OwnSyntheticValue"), failure)

    def test_health_child_malformed_status_failures_and_responses_never_raise_or_become_false_success(self):
        for value in [
            [],
            None,
            {**self.result, "extra": True},
            {"status": "PASSED"},
            *[{**self.result, "status": value} for value in [[], {}, None, True, "UNKNOWN"]],
            *[{**self.result, "failures": value} for value in [None, {}, "", [None], ["UNKNOWN"], ["HTTPS_CONTENT_FAILED"]]],
            *[{**self.result, "responses": value} for value in [None, [], {}, {"https": self.response}]],
            {**self.result, "status": "FAILED"},
            {**self.result, "status": "FAILED", "failures": ["HTTPS_CONTENT_FAILED", "HTTPS_CONTENT_FAILED"]},
        ]:
            self.output(value)
            with self.subTest(value=value):
                self.unavailable()
        for raw in [b"", b"not-json", b"\xff", b"{}{}"]:
            self.process.communicate.return_value = (raw, None)
            with self.subTest(raw=raw):
                self.unavailable()

    def test_health_child_rejects_malformed_probe_fields_without_persisting_invalid_result(self):
        for field, value in [
            ("status", True),
            ("status", []),
            ("status", 99),
            ("status", 600),
            ("html", "true"),
            ("location", None),
            ("location", "x" * 4097),
            ("release", []),
            ("content_sha256", []),
            ("content_sha256", "z" * 64),
            ("extra", True),
        ]:
            self.output({**self.result, "responses": {**self.responses, "https": {**self.response, field: value}}})
            with self.subTest(field=field, value=value):
                self.unavailable()
        self.output({**self.result, "responses": {**self.responses, "https": {"status": None, "html": False, "location": ""}}})
        self.unavailable()

    def test_health_child_output_deadline_authorization_and_anonymous_status_have_exact_limits(self):
        for size in [32767, 32768, 32769]:
            self.output(self.result, size)
            with self.subTest(bytes=size):
                if size > 32768:
                    self.unavailable()
                else:
                    self.assertEqual(collect_site_health(self.url), self.result)
        self.output(self.result)
        for value in [None, [], False, "x" * 4097]:
            before = self.launch.call_count
            with self.subTest(input_type=type(value).__name__), self.assertRaises(ValueError):
                collect_site_health(value)
            self.assertEqual(self.launch.call_count, before)
        for length in [4095, 4096]:
            self.output({**self.result, "responses": {**self.responses, "https_anonymous": {**self.response, "status": 401, "html": False}}})
            with self.subTest(authorization_length=length):
                self.assertEqual(collect_site_health(self.url, authorization="x" * length)["status"], "PASSED")
        self.output(self.result)
        for timeout in [False, None, "40", 0, -1, 59.999, 60, 60.001, float("nan"), float("inf")]:
            with self.subTest(timeout=timeout):
                if type(timeout) not in {int, float} or not 0 < timeout <= 60:
                    with self.assertRaises(ValueError):
                        collect_site_health(self.url, timeout=timeout)
                else:
                    self.assertEqual(collect_site_health(self.url, timeout=timeout), self.result)
        for value in [True, "401", None, 0, 201]:
            with self.subTest(anonymous_status=value), self.assertRaises(ValueError):
                collect_site_health(self.url, anonymous_status=value)
        for value in [True, [], "x" * 4097]:
            with self.subTest(authorization_length=len(value) if isinstance(value, str) else None), self.assertRaises(ValueError):
                collect_site_health(self.url, authorization=value)
        self.process.returncode = 2
        self.unavailable()

    def test_health_child_timeout_returns_explicit_failure_and_interrupt_kills_only_own_process_group(self):
        for error in [subprocess.TimeoutExpired("own", 40), KeyboardInterrupt(), OSError()]:
            self.process.communicate.side_effect = error
            self.kill.reset_mock()
            self.process.wait.reset_mock()
            with self.subTest(error=type(error).__name__):
                if isinstance(error, subprocess.TimeoutExpired):
                    self.assertEqual(collect_site_health(self.url), {"status": "FAILED", "failures": ["TIMEOUT"], "responses": {}})
                else:
                    with self.assertRaises(type(error)):
                        collect_site_health(self.url)
            self.kill.assert_called_once_with(self.process.pid, signal.SIGKILL)
            self.process.wait.assert_called_once_with(timeout=5)
