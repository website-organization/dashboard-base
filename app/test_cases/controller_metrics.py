import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from app.controller_test_source import controller_module


class ControllerMetricCases(unittest.TestCase):
    def setUp(self):
        self.module = controller_module("hosting_resources")
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-metrics-")))
        self.path = self.root / "access.log"
        self.now = datetime(2026, 1, 1, 12, tzinfo=UTC)

    def test_request_window_percentile_errors_and_time_boundaries(self):
        records = [{"at": (self.now - timedelta(seconds=1)).isoformat(), "seconds": value / 100, "status": 200} for value in range(1, 21)]
        records.extend(
            [
                {"at": (self.now - timedelta(seconds=300)).isoformat(), "seconds": 99, "status": 500},
                {"at": (self.now + timedelta(seconds=5)).isoformat(), "seconds": 0.5, "status": 503},
                {"at": (self.now + timedelta(seconds=5, microseconds=1)).isoformat(), "seconds": 99, "status": 500},
            ]
        )
        self.path.write_text("\n".join(map(json.dumps, records)) + "\n")
        self.assertEqual(
            self.module.request_metrics(self.path, self.now),
            {
                "window_seconds": 300,
                "requests": 21,
                "server_errors": 1,
                "response_p95_seconds": 0.2,
                "complete": True,
            },
        )

    def test_invalid_measurement_never_becomes_zero_traffic(self):
        valid = {"at": self.now.isoformat(), "status": 200, "seconds": 0.1}
        for changes in [
            {"status": 99},
            {"status": 600},
            {"status": True},
            {"status": None},
            {"seconds": True},
            {"seconds": -1},
            {"seconds": 3601},
            {"seconds": float("inf")},
            {"seconds": float("nan")},
            {"seconds": None},
            {"at": self.now.replace(tzinfo=None).isoformat()},
            {"at": "invalid"},
        ]:
            with self.subTest(changes=changes):
                self.path.write_text(json.dumps({**valid, **changes}) + "\n")
                result = self.module.request_metrics(self.path, self.now)
                self.assertIsNone(result["requests"])
                self.assertFalse(result["complete"])
        for content in ["{broken\n", "x" * 513 + "\n", "{}\n"]:
            with self.subTest(content=content[:20]):
                self.path.write_text(content)
                self.assertIsNone(self.module.request_metrics(self.path, self.now)["response_p95_seconds"])

    def test_missing_log_and_genuine_empty_window_differ(self):
        self.assertEqual(self.module.request_metrics(self.path, self.now)["requests"], None)
        self.path.touch()
        result = self.module.request_metrics(self.path, self.now)
        self.assertEqual((result["requests"], result["server_errors"], result["complete"]), (0, 0, True))
        self.assertIsNone(result["response_p95_seconds"])

    def test_truncated_log_requires_evidence_covering_full_window(self):
        current = json.dumps({"at": self.now.isoformat(), "status": 200, "seconds": 0.1}).encode() + b"\n"
        old = json.dumps({"at": (self.now - timedelta(seconds=300)).isoformat(), "status": 200, "seconds": 0.1}).encode() + b"\n"
        for covered in [False, True]:
            with self.subTest(covered=covered):
                self.path.write_bytes(b"x" * (8 * 1024 * 1024) + b"\n" + (old if covered else b"") + current)
                result = self.module.request_metrics(self.path, self.now)
                self.assertEqual((result["requests"], result["complete"]), (1, covered))
