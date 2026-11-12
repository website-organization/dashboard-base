import os
from copy import deepcopy
from datetime import datetime, timedelta
from unittest.mock import patch

from app.admin_lead_progress import lead_report_progress, validate_lead_progress
from app.test_cases.lead_progress_fixture import LeadProgressFixture


class LeadProgressCases(LeadProgressFixture):
    def test_live_lead_progress_reports_only_completed_prefix_and_actual_current_step(self):
        for count in range(7):
            for active in [False, True]:
                with self.subTest(completed=count, active=active):
                    checks = validate_lead_progress(self.progress(count, active), self.state, self.job.id)
                    self.assertEqual(sum(check["status"] == "PASSED" for check in checks), count)
                    self.assertEqual(sum(check["status"] == "RUNNING" for check in checks), int(active and count < 6))
                    self.assertEqual([check["duration_ms"] for check in checks[:count]], list(range(count)))
                    self.assertTrue(all(check["duration_ms"] is None for check in checks[count:]))
                    self.assertTrue(all(check["status"] != "PASSED" for check in checks[count:]))

    def test_live_lead_progress_rejects_foreign_malformed_or_impossible_progress_without_changing_report(self):
        original = self.progress()
        variants = [None, [], {}, {**original, "extra": True}]
        variants.extend({**original, "jobId": value} for value in [True, 23.0, "23", None, 24])
        variants.extend({**original, "active_step": value} for value in [True, [], "desktop_draft", "admin_processed", "foreign"])
        variants.extend({**original, "steps": value} for value in [None, [], original["steps"][::-1], original["steps"] * 2])
        variants.extend({**original, "checks": value} for value in [None, "desktop_draft", [], ["foreign"]])
        variants.append({**original, "id": "b" * 32})
        expiry = datetime.fromisoformat(self.state["expires_at"])
        times = ["invalid", (expiry - timedelta(minutes=6)).isoformat(), expiry.isoformat()]
        variants.extend({**original, "checkedAt": value} for value in times)
        for value in variants:
            with self.subTest(value=value):
                with self.assertRaises((ValueError, TypeError)):
                    validate_lead_progress(value, self.state, self.job.id)
                self.publish(value)
                self.assertIs(lead_report_progress(self.job, self.report), self.report)
                self.assertEqual(self.report, {"status": "RUNNING", "checks": []})

    def test_live_lead_progress_never_overrides_terminal_cleanup_or_prior_completed_evidence(self):
        self.publish(self.progress())
        checks = lead_report_progress(self.job, self.report)["checks"]
        self.assertEqual([check["status"] for check in checks], ["PASSED", "PASSED", "RUNNING", "SKIPPED", "SKIPPED", "SKIPPED"])
        for status in ["DONE", "FAILED", "CANCELLED"]:
            with self.subTest(status=status):
                self.job.status = status
                self.assertIs(lead_report_progress(self.job, self.report), self.report)
        self.job.status = "RUNNING"
        for report in [{**self.report, "completed_at": "own-terminal"}, {**self.report, "checks": [{**checks[0], "duration_ms": 99}]}]:
            with self.subTest(report=report):
                self.assertIs(lead_report_progress(self.job, report), report)
        self.job.payload["pending_result"] = {"status": "FAILED"}
        self.assertIs(lead_report_progress(self.job, self.report), self.report)
        self.job.payload.pop("pending_result")
        self.publish(self.progress(1))
        prior = {**self.report, "checks": checks[:2]}
        self.assertIs(lead_report_progress(self.job, prior), prior)

    def test_live_lead_progress_ignores_unsafe_files_without_following_links_or_waiting_on_fifo(self):
        original = self.progress()
        external = self.directory / "own-unrelated"
        external.write_text("own unchanged bytes")
        kinds = ["missing", "link", "directory", "fifo", "world-readable", "oversized", "wrong-owner", "invalid-json"]
        for kind in kinds:
            with self.subTest(kind=kind):
                if kind == "link":
                    self.path.symlink_to(external)
                elif kind == "directory":
                    self.path.mkdir()
                elif kind == "fifo":
                    os.mkfifo(self.path, 0o640)
                elif kind != "missing":
                    self.publish(original)
                    if kind == "world-readable":
                        self.path.chmod(0o644)
                    elif kind == "oversized":
                        self.path.write_bytes(b"x" * 8193)
                    elif kind == "wrong-owner":
                        self.application.config["MOCK_BROWSER_UID"] += 1
                    elif kind == "invalid-json":
                        self.path.write_text("{")
                self.assertIs(lead_report_progress(self.job, self.report), self.report)
                self.assertEqual(external.read_text(), "own unchanged bytes")
                self.application.config["MOCK_BROWSER_UID"] = os.geteuid()
                if kind == "directory":
                    self.path.rmdir()
                else:
                    self.path.unlink(missing_ok=True)

    def test_live_failed_step_is_not_passed_and_cannot_claim_a_later_active_step(self):
        value = self.progress(2, False)
        value["checks"].pop()
        value["steps"][-1]["status"] = "FAILED"
        checks = validate_lead_progress(value, self.state, self.job.id)
        self.assertEqual([check["status"] for check in checks], ["PASSED", "FAILED", *["SKIPPED"] * 4])
        changed = deepcopy(value)
        changed["active_step"] = "mobile_saved"
        with self.assertRaises(ValueError):
            validate_lead_progress(changed, self.state, self.job.id)

    def test_live_progress_timestamp_has_exact_window_and_clock_tolerance_boundaries(self):
        value = self.progress()
        now = datetime.fromisoformat(value["checkedAt"])
        expiry = datetime.fromisoformat(self.state["expires_at"])

        class FixedDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return now

        lower, upper = expiry - timedelta(minutes=5), now + timedelta(seconds=5)
        boundaries = [(lower, -1, False), (lower, 0, True), (lower, 1, True), (upper, -1, True), (upper, 0, True), (upper, 1, False)]
        with patch("app.admin_lead_progress.datetime", FixedDatetime):
            for point, offset, accepted in boundaries:
                with self.subTest(boundary=point.isoformat(), microseconds=offset):
                    changed = {**value, "checkedAt": (point + timedelta(microseconds=offset)).isoformat()}
                    if accepted:
                        self.assertEqual(len(validate_lead_progress(changed, self.state, self.job.id)), 6)
                    else:
                        with self.assertRaises(ValueError):
                            validate_lead_progress(changed, self.state, self.job.id)
            expiry = now + timedelta(seconds=3)
            for offset in [-1, 0, 1]:
                with self.subTest(expiry_microseconds=offset):
                    changed = {**value, "checkedAt": (expiry + timedelta(microseconds=offset)).isoformat()}
                    state = {**self.state, "expires_at": expiry.isoformat()}
                    if offset <= 0:
                        self.assertEqual(len(validate_lead_progress(changed, state, self.job.id)), 6)
                    else:
                        with self.assertRaises(ValueError):
                            validate_lead_progress(changed, state, self.job.id)
