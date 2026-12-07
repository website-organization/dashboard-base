import unittest
from types import SimpleNamespace

from app.build_steps import updated_build_steps
from app.job_build_progress import job_build_progress
from app.job_descriptions import failure_description, job_step
from app.job_inventory import retry_blocked_reason, views
from app.job_retry import build_retry_blocker


class JobRuleCases(unittest.TestCase):
    def test_build_steps_preserve_timestamps_and_restart_attempts_without_approving_unperformed_work(self):
        state = {"build_steps": updated_build_steps({}, "SOURCE_CAPTURE", "2026-11-19T10:00:00+00:00")}
        state["build_steps"] = updated_build_steps(state, "SOURCE_READY", "2026-11-19T10:01:00+00:00")
        record = state["build_steps"]["original_pages"]
        self.assertEqual((record["status"], record["attempts"], record["started_at"]), ("PASSED", 1, "2026-11-19T10:00:00+00:00"))
        state["build_steps"] = updated_build_steps(state, "SOURCE_CAPTURE", "2026-11-19T10:02:00+00:00")
        self.assertEqual(state["build_steps"]["original_pages"]["attempts"], 2)
        self.assertIsNone(state["build_steps"]["original_pages"]["finished_at"])
        job = SimpleNamespace(status="FAILED", last_error="SourceUnavailable")
        build = SimpleNamespace(update_request_id=None, review=state, status="FAILED")
        result = {entry["id"]: entry for entry in job_build_progress(job, build)["steps"]}
        self.assertEqual(result["original_pages"]["status"], "FAILED")
        self.assertIsNotNone(result["original_pages"]["reason"])
        self.assertEqual(result["original_verification"]["status"], "PENDING")
        self.assertEqual(result["admin_review"]["status"], "PENDING")
        build.status, state["source_review"] = "SOURCE_REVIEW", "56 Produktzuordnungen fehlen auf der Originalseite"
        blocked = {entry["id"]: entry for entry in job_build_progress(job, build)["steps"]}["original_functions"]
        self.assertEqual(blocked["status"], "BLOCKED")
        self.assertEqual(blocked["reason"], state["source_review"])

    def test_failed_jobs_are_also_history(self):
        self.assertIn("FAILED", views["FAILED"])
        self.assertEqual(set(views["HISTORY"]), {"DONE", "COMPLETED", "FAILED", "CANCELLED"})
        self.assertNotIn("COMPLETED", views["FAILED"])
        self.assertNotIn("CANCELLED", views["FAILED"])
        self.assertEqual(set(views["RUNNING"]) & set(views["HISTORY"]), set())

    def test_retry_rejects_active_test_unknown_and_invalid_context(self):
        base = {"status": "FAILED", "kind": "MAIL", "payload": {}, "last_error": None}
        for changes in [
            {"status": "PENDING"},
            {"status": "RUNNING"},
            {"status": "DONE"},
            {"status": "CANCELLED"},
            {"kind": "ADMIN_TEST"},
            {"kind": "MOCK_RUN"},
            {"kind": "UNKNOWN"},
            {"payload": None},
            {"kind": "BUILD", "payload": {"build_id": True}},
            {"kind": "UPDATE", "payload": {"update_request_id": 0}},
            {"kind": "PREVIEW", "payload": {"build_id": 2147483648}},
            {"kind": "PUBLISH", "payload": {"domain_id": True, "generation": 1}},
            {"last_error": "MailDeliveryUncertain"},
        ]:
            with self.subTest(changes=changes):
                self.assertIsInstance(retry_blocked_reason(SimpleNamespace(**{**base, **changes})), str)
        self.assertIsNone(retry_blocked_reason(SimpleNamespace(**base)))

    def test_build_retry_preserves_published_and_generated_work(self):
        for status, commit, review, blocked in [
            ("PUSHED", "a" * 40, {}, False),
            ("SOURCE_REVIEW", None, {}, False),
            ("SOURCE_REVIEW", "a" * 40, {}, True),
            ("SOURCE_REVIEW", None, {"commit_sha": "a" * 40}, True),
            ("SOURCE_REVIEW", None, {"response": {}}, True),
            ("VALIDATION_FAILED", None, {}, True),
            ("VALIDATION_FAILED", None, {"response": {}, "validation_error": None}, True),
            ("VALIDATION_FAILED", None, {"response": {}, "validation_error": {"message": "lint"}}, False),
        ]:
            with self.subTest(status=status, commit=commit, review=review):
                build = SimpleNamespace(status=status, commit_sha=commit, review=review)
                self.assertEqual(build_retry_blocker(build) is not None, blocked)
        self.assertIsNone(build_retry_blocker(None))

    def test_wait_and_failure_descriptions(self):
        job = SimpleNamespace(status="PENDING", wait_reason="HOSTING_CAPACITY_PENDING", last_error=None)
        self.assertIn("Hostingkapazität", job_step(job, None))
        job.wait_reason, job.last_error = None, "Timeout"
        self.assertIn("Versuch", job_step(job, None))
        job.status = "CANCELLED"
        self.assertEqual(job_step(job, None), "Bewusst beendet")
        self.assertIsNone(failure_description(None))
        self.assertIn("Mail-Tab", failure_description("MailDeliveryUncertain"))
        self.assertIn("NewError", failure_description("NewError"))
