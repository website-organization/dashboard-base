import json
import os
import subprocess
import unittest
from copy import deepcopy
from unittest.mock import patch

from app.test_cases.report_fixtures import (
    ExpectedFailure,
    ParameterFailure,
    SetupFailure,
    SkippedCase,
    TeardownFailure,
    UnexpectedSuccess,
    child_record,
)
from app.unit_result import execute_unit


class ReportIntegrityCases(unittest.TestCase):
    def test_parameter_failures_and_partial_success_remain_visible(self):
        record = execute_unit("own-controlled", ("Own controlled check", ParameterFailure, "exercise"))
        self.assertEqual(record["status"], "FAILED")
        self.assertEqual([case["status"] for case in record["cases"]], ["PASSED", "FAILED"])
        self.assertIn("AssertionError", record["cases"][1]["message"])
        self.assertEqual(record["cases"][0]["kind"], "PARAMETERIZED")
        self.assertIsNone(record["cases"][0]["message"])

    def test_skip_setup_teardown_and_expected_failures_never_pass(self):
        for case in [SkippedCase, SetupFailure, TeardownFailure, ExpectedFailure, UnexpectedSuccess]:
            with self.subTest(case=case.__name__):
                record = execute_unit("own-controlled", ("Own controlled check", case, "exercise"))
                self.assertEqual(record["status"], "FAILED")
                self.assertTrue(record["message"])
                self.assertTrue(record["cases"])
                self.assertGreaterEqual(record["duration_ms"], 0)

    def test_group_completion_requires_every_selected_check(self):
        from app.unit_reports import grouped_report

        identifiers = ["tax-exclusive", "tax-inclusive"]
        first = {"id": identifiers[0], "status": "PASSED", "duration_ms": 3}
        second = {"id": identifiers[1], "status": "PASSED", "duration_ms": 7}
        for checks, terminal, expected, completed, duration in [
            ([], None, "QUEUED", 0, 0),
            ([first], None, "RUNNING", 1, 3),
            ([first, second], None, "PASSED", 2, 10),
            ([first], "CANCELLED", "CANCELLED", 1, 3),
            ([], "FAILED", "FAILED", 0, 0),
            ([first, {**second, "status": "FAILED"}], "CANCELLED", "FAILED", 2, 10),
        ]:
            with self.subTest(terminal=terminal, expected=expected):
                report = grouped_report(identifiers, checks, terminal)
                self.assertEqual(len(report), 1)
                self.assertEqual((report[0]["status"], report[0]["completed"], report[0]["duration_ms"]), (expected, completed, duration))

    def test_child_report_rejects_incomplete_or_forged_success(self):
        from app.unit_process import isolated_unit

        valid = child_record()
        malformed = [
            None,
            [],
            {**valid, "id": "another-check"},
            {**valid, "status": "SKIPPED"},
            {**valid, "duration_ms": True},
            {**valid, "duration_ms": -1},
            {**valid, "cases": []},
            {**valid, "cases": [None]},
            {**valid, "cases": [{"status": "PASSED"}]},
            {**valid, "message": []},
            {**valid, "name": None},
        ]
        for field, value in [("name", None), ("status", "SKIPPED"), ("duration_ms", True), ("kind", "invented"), ("message", {})]:
            record = deepcopy(valid)
            record["cases"][0][field] = value
            malformed.append(record)
        for record in [valid, *malformed]:
            with self.subTest(record=record):
                child = subprocess.CompletedProcess([], 0, json.dumps(record).encode(), b"")
                with patch("app.unit_process.subprocess.run", return_value=child):
                    result = isolated_unit("tax-exclusive")
                self.assertEqual(result["status"], "PASSED" if record is valid else "FAILED")
        for status in ["FAILED", "SKIPPED"]:
            with self.subTest(valid_failed_case=status):
                record = deepcopy(valid)
                record.update(status="FAILED", message="Own reported failure")
                record["cases"][0].update(status=status, message="Own case failure")
                child = subprocess.CompletedProcess([], 0, json.dumps(record).encode(), b"")
                with patch("app.unit_process.subprocess.run", return_value=child):
                    result = isolated_unit("tax-exclusive")
                self.assertEqual(result["cases"], record["cases"])
                self.assertEqual(result["message"], "Own reported failure")

    def test_child_failure_timing_and_configuration_boundary(self):
        from app.unit_process import isolated_unit

        child = subprocess.CompletedProcess([], 1, b"", b"Own process error")
        failure_modes = [child, subprocess.CompletedProcess([], 0, b"not-json", b""), OSError("Own launch error"), subprocess.TimeoutExpired([], 120)]
        for mode in failure_modes:
            with self.subTest(mode=type(mode).__name__):
                settings = {"side_effect": mode} if isinstance(mode, Exception) else {"return_value": mode}
                with (
                    patch.dict(os.environ, {"DATABASE_URL": "own-invalid", "GMAIL_CREDENTIALS_FILE": "own-invalid", "DEVOPS_TOKEN": "own-invalid"}),
                    patch("app.unit_process.subprocess.run", **settings) as process,
                    patch("app.unit_process.time.monotonic", side_effect=[1.0, 1.25]),
                ):
                    result = isolated_unit("tax-exclusive")
                self.assertEqual((result["status"], result["duration_ms"]), ("FAILED", 250))
                self.assertEqual(set(process.call_args.kwargs["env"]), {"PATH", "LANG", "PYTHONHASHSEED", "PYTHONDONTWRITEBYTECODE"})
                self.assertEqual(process.call_args.kwargs["stdin"], subprocess.DEVNULL)
                self.assertEqual(process.call_args.kwargs["timeout"], 120)
                self.assertEqual(process.call_args.kwargs["umask"], 0o077)
        with self.assertRaises(ValueError):
            isolated_unit("not-in-catalog")
