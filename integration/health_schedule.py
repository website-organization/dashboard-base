from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from flask import g

from app.build_progress import JobLeaseLost
from app.database import database
from app.models import Job, Target
from app.queue import claim
from app.website_health_candidates import website_health_candidates
from app.website_health_schedule import schedule_website_health, scheduled_website_health
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualHealthScheduleCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.preview = ready_preview(self)
        self.now = datetime.now(UTC)
        self.payload = {"slug": self.preview.customer.slug, "mode": "preview", "commit": "a" * 40, "sequence": 1}

    def test_actual_health_schedule_uses_exact_three_hour_boundary_and_deduplicates_same_release_bucket(self):
        with patch("app.website_health_schedule.datetime") as clock:
            clock.now.return_value = self.now
            for difference in [1, 0, -1]:
                self.preview.health.checked_at = self.now - timedelta(hours=3) + timedelta(microseconds=difference)
                database.session.commit()
                with self.subTest(boundary_microseconds=difference):
                    self.assertEqual(schedule_website_health(), 0 if difference > 0 else 1)
                    self.assertEqual(database.session.query(Job).filter_by(kind="WEBSITE_HEALTH").count(), 0 if difference > 0 else 1)
            clock.now.return_value = self.now + timedelta(hours=3)
            self.assertEqual(schedule_website_health(), 1)
            self.assertEqual(database.session.query(Job).filter_by(kind="WEBSITE_HEALTH").count(), 2)
            self.assertTrue(all(job.payload == self.payload for job in database.session.query(Job).filter_by(kind="WEBSITE_HEALTH")))

    def test_actual_health_candidates_exclude_revoked_retired_expired_and_missing_preview(self):
        self.assertEqual([(slug, mode) for slug, mode, _ in website_health_candidates()], [(self.preview.customer.slug, "preview")])
        target = database.session.get(Target, self.preview.customer.target_id)
        for row, field, value in [
            (target, "email_approved", False),
            (target, "consent_at", None),
            (self.preview.customer, "demo_retired_at", self.now),
            (self.preview.customer, "demo_expires_at", self.now - timedelta(seconds=1)),
        ]:
            original = getattr(row, field)
            setattr(row, field, value)
            database.session.commit()
            with self.subTest(field=field):
                self.assertEqual(website_health_candidates(), [])
            setattr(row, field, original)
            database.session.commit()
        (self.preview.root / self.preview.customer.slug / "current").unlink()
        self.assertEqual(website_health_candidates(), [])

    def test_actual_scheduled_health_validates_payload_and_skips_superseded_version_before_external_probe(self):
        with patch("app.website_health.collect_site_health", return_value={"status": "PASSED", "failures": []}) as boundary:
            for payload in [
                [],
                {},
                {**self.payload, "extra": True},
                {**self.payload, "sequence": True},
                {**self.payload, "sequence": 1000000000000},
                {**self.payload, "slug": "../own"},
                {**self.payload, "mode": "unknown"},
                {**self.payload, "commit": "bad"},
            ]:
                with self.subTest(payload=payload), self.assertRaises(ValueError):
                    scheduled_website_health(payload)
            self.assertIsNone(scheduled_website_health({**self.payload, "sequence": 2}))
            self.assertIsNone(scheduled_website_health({**self.payload, "commit": "f" * 40}))
            boundary.assert_not_called()
            result = scheduled_website_health(self.payload)
            self.assertEqual((result.slug, result.mode, result.status), (self.preview.customer.slug, "preview", "PASSED"))
            self.assertEqual(boundary.call_count, 1)

    def test_actual_scheduled_health_rejects_lost_worker_lease_before_any_probe_or_health_mutation(self):
        self.preview.health.checked_at = self.now - timedelta(hours=4)
        database.session.commit()
        schedule_website_health()
        for job in database.session.query(Job).filter(Job.kind != "WEBSITE_HEALTH"):
            job.available_at = self.now + timedelta(days=1)
        database.session.commit()
        envelope = claim()
        self.assertEqual(envelope["kind"], "WEBSITE_HEALTH")
        g.job_envelope = envelope
        self.addCleanup(g.pop, "job_envelope", None)
        database.session.get(Job, envelope["id"]).lease_token = "f" * 32
        database.session.commit()
        original = self.preview.health.checked_at
        with patch("app.website_health.collect_site_health") as boundary:
            with self.assertRaises(JobLeaseLost):
                scheduled_website_health(self.payload)
            boundary.assert_not_called()
        self.assertEqual(self.preview.health.checked_at, original)
