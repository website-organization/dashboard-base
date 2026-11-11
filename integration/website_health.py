import json
from unittest.mock import patch

from app.database import database
from app.models import AuditLog, WebsiteHealth
from app.preview_address import preview_url
from app.preview_health_access import valid_health_authorization
from app.website_health import HealthAlreadyRunning, health_lock, perform_health
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualWebsiteHealthCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.preview = ready_preview(self)

    def test_actual_health_upserts_same_preview_identity_records_failure_and_recovers_without_duplicate(self):
        slug = self.preview.customer.slug
        identifier = self.preview.health.id
        with patch("app.website_health.collect_site_health", return_value={"status": "FAILED", "failures": ["HTTPS_CONTENT_FAILED"]}) as boundary:
            failed = perform_health(slug, actor_id=self.preview.admin.id)
            self.assertEqual((failed.id, failed.status, failed.result["failures"]), (identifier, "FAILED", ["HTTPS_CONTENT_FAILED"]))
            self.assertEqual(boundary.call_args.args[0], preview_url(slug))
            authorization = boundary.call_args.args[1]
            self.assertTrue(authorization.startswith("Health "))
            self.assertTrue(valid_health_authorization(self.preview.customer, self.preview.publication, authorization.split(" ", 1)[1]))
        with patch("app.website_health.collect_site_health", return_value={"status": "PASSED", "failures": []}):
            recovered = perform_health(slug)
        self.assertEqual((recovered.id, recovered.status, recovered.result["failures"]), (identifier, "PASSED", []))
        self.assertEqual(database.session.query(WebsiteHealth).count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CHECK_WEBSITE", actor_id=self.preview.admin.id).count(), 1)

    def test_actual_publication_change_during_external_health_probe_cannot_be_reported_as_passed(self):
        def change_release(*arguments):
            release = self.preview.release.parent / ("000000000002-" + "c" * 40)
            release.mkdir()
            (release / "index.html").write_text("Own next release")
            (release / ".website-release.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "slug": self.preview.customer.slug,
                        "commit": "c" * 40,
                        "sequence": 2,
                        "source_tree": "d" * 40,
                    }
                )
            )
            current = self.preview.root / self.preview.customer.slug / "current"
            current.unlink()
            current.symlink_to("releases/" + release.name)
            return {"status": "PASSED", "failures": []}

        with patch("app.website_health.collect_site_health", side_effect=change_release):
            record = perform_health(self.preview.customer.slug)
        self.assertEqual((record.status, record.commit_sha, record.release_sequence), ("FAILED", "a" * 40, 1))
        self.assertEqual(record.result["failures"], ["PUBLICATION_CHANGED"])

    def test_actual_health_lock_and_provider_failure_preserve_previous_record_and_release_lock(self):
        slug = self.preview.customer.slug
        original = self.preview.health.checked_at
        with health_lock(slug), patch("app.website_health.collect_site_health") as boundary:
            with self.assertRaises(HealthAlreadyRunning):
                perform_health(slug)
            boundary.assert_not_called()
        with (
            patch("app.website_health.collect_site_health", side_effect=RuntimeError("Own external probe failure")),
            self.assertRaisesRegex(RuntimeError, "Own external probe failure"),
        ):
            perform_health(slug)
        database.session.rollback()
        self.assertEqual(database.session.query(WebsiteHealth).one().checked_at, original)
        with patch("app.website_health.collect_site_health", return_value={"status": "PASSED", "failures": []}):
            self.assertEqual(perform_health(slug).status, "PASSED")
