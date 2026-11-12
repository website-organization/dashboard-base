import json
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.database import database
from app.job_deferred import JobDeferred
from app.models import Target
from app.website_health import health_lock
from app.website_preview import PreviewUnavailable, check_preview
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualPreviewWorkerCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = ready_preview(self)
        self.payload = {"build_id": self.selected.build.id}

    def clock(self, age):
        fixed = datetime(2026, 11, 12, 12, tzinfo=UTC)

        class Clock(datetime):
            @classmethod
            def now(cls, timezone=None):
                return fixed.astimezone(timezone)

        review = dict(self.selected.build.review)
        review["preview"] = {"started_at": (fixed - age).isoformat()}
        self.selected.build.review = review
        database.session.commit()
        return patch("app.website_preview.datetime", Clock)

    def test_actual_unpublished_source_and_busy_health_have_exact_deadlines_without_external_probe(self):
        proof = self.selected.release / ".website-release.json"
        original = json.loads(proof.read_text())
        for scope in ["PUBLICATION", "HEALTH"]:
            proof.write_text(json.dumps({**original, "source_tree": "c" * 40} if scope == "PUBLICATION" else original))
            for offset in [-1, 0, 1]:
                with self.subTest(scope=scope, deadline_microseconds=offset):
                    age = timedelta(seconds=1800, microseconds=offset)
                    expected = JobDeferred if offset < 0 else PreviewUnavailable
                    with self.clock(age), patch("app.website_health.collect_site_health") as external:
                        if scope == "HEALTH":
                            with health_lock(self.selected.customer.slug), self.assertRaises(expected):
                                check_preview(self.payload)
                        else:
                            with self.assertRaises(expected):
                                check_preview(self.payload)
                        external.assert_not_called()
                    state = self.selected.build.review["preview"]
                    self.assertEqual(state["status"], scope + ("_PENDING" if offset < 0 else "_TIMEOUT"))
                    self.assertEqual(self.selected.customer.preview_status, "PENDING")
                    self.assertNotIn("health_status", state)

    def test_actual_health_sql_result_cannot_turn_failure_or_changed_consent_into_approved_preview(self):
        def changed_consent(url, authorization):
            self.assertTrue(authorization.startswith("Health "))
            target = database.session.get(Target, self.selected.customer.target_id)
            target.email_approved = False
            database.session.commit()
            return {"status": "PASSED", "failures": []}

        for result, expected in [
            ({"status": "FAILED", "failures": ["HTTPS_CONTENT_FAILED"]}, "HEALTH_FAILED"),
            (changed_consent, "APPROVAL_CHANGED"),
        ]:
            with self.subTest(expected=expected):
                options = {"side_effect": result} if callable(result) else {"return_value": result}
                with patch("app.website_health.collect_site_health", **options) as external, self.assertRaises(PreviewUnavailable):
                    check_preview(self.payload)
                external.assert_called_once()
                self.assertEqual(self.selected.build.review["preview"]["status"], expected)
                self.assertEqual(self.selected.customer.preview_status, "PENDING")

    def test_actual_matching_health_preserves_manual_approval_but_missing_build_checks_stop_before_probe(self):
        with patch("app.website_health.collect_site_health", return_value={"status": "PASSED", "failures": []}) as external:
            with self.subTest(exact_manual_approval_is_preserved=True):
                check_preview(self.payload)
                self.assertEqual(self.selected.build.review["preview"]["status"], "APPROVED")
                self.assertEqual(self.selected.customer.preview_status, "READY")
                external.assert_called_once()
            review = {key: value for key, value in self.selected.build.review.items() if key != "manual_approval"}
            self.selected.build.review = review
            database.session.commit()
            with self.subTest(passed_health_never_replaces_missing_manual_approval=True):
                check_preview(self.payload)
                self.assertEqual(self.selected.build.review["preview"]["status"], "REVIEW_REQUIRED")
                self.assertEqual(self.selected.customer.preview_status, "REVIEW_PENDING")
                self.assertEqual(external.call_count, 2)
            review = dict(self.selected.build.review)
            review["checks"] = {**review["checks"], "lint": "FAILED"}
            self.selected.build.review = review
            database.session.commit()
            with self.subTest(incomplete_build_stops_before_external_probe=True):
                with self.assertRaises(PreviewUnavailable):
                    check_preview(self.payload)
                self.assertEqual(external.call_count, 2)
                self.assertEqual(self.selected.build.review, review)
