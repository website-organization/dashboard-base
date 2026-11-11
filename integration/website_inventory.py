from datetime import UTC, datetime, timedelta

from app.database import database
from app.models import Job, WebsiteBuild
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualWebsiteInventoryCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.preview = ready_preview(self)

    def record(self, **query):
        response = self.preview.admin_client.get("/api/websites", query_string=query)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json["total"], 1)
        return response.json["items"][0]

    def test_actual_website_inventory_binds_latest_real_build_release_health_and_preview_host(self):
        current = self.record(view="preview")
        self.assertEqual((current["publication_status"], current["preview_available"]), ("READY", True))
        self.assertEqual((current["preview_commit"], current["preview_sequence"]), ("a" * 40, 1))
        self.assertEqual((current["preview_hosting_ipv4"], current["hosting_ipv4"]), ("31.70.152.194", None))
        self.assertEqual((current["health"]["status"], current["health"]["stale"]), ("PASSED", False))
        database.session.add(WebsiteBuild(customer_id=self.preview.customer.id, status="UNCHANGED", commit_sha=None))
        database.session.commit()
        self.assertEqual(self.record()["build_status"], "PUSHED")
        self.preview.health.commit_sha = "f" * 40
        database.session.commit()
        self.assertTrue(self.record(view="preview")["health"]["stale"])
        self.assertEqual(self.preview.admin_client.get("/api/websites?view=live").json["total"], 0)

    def test_actual_website_inventory_failed_job_must_reference_current_build_with_integer_identity(self):
        job = Job(kind="PREVIEW", deduplication_key="own-inventory-preview", status="FAILED", payload={"build_id": True})
        database.session.add(job)
        database.session.commit()
        self.assertEqual(self.record()["publication_status"], "READY")
        job.payload = {"build_id": self.preview.build.id}
        database.session.commit()
        self.assertEqual(self.record()["publication_status"], "FAILED")
        job.status = "CANCELLED"
        database.session.commit()
        self.assertEqual(self.record()["publication_status"], "READY")
        self.preview.build.commit_sha = "f" * 40
        database.session.commit()
        self.assertEqual(self.record()["publication_status"], "READY")
        self.preview.build.review = {**self.preview.build.review, "source_tree": "c" * 40}
        database.session.commit()
        self.assertEqual(self.record()["publication_status"], "PUBLICATION_PENDING")

    def test_actual_website_inventory_expiration_and_retirement_never_claim_available_preview(self):
        self.preview.customer.demo_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        current = self.record()
        self.assertEqual((current["publication_status"], current["demo_lifecycle_status"]), ("EXPIRED", "EXPIRED"))
        self.assertFalse(current["preview_available"])
        self.assertEqual(self.preview.admin_client.get("/api/websites?view=preview").json["total"], 0)
        self.preview.customer.demo_retired_at = datetime.now(UTC)
        self.preview.customer.preview_status = "RETIRED"
        (self.preview.root / self.preview.customer.slug / "current").unlink()
        database.session.commit()
        current = self.record()
        self.assertEqual(current["publication_status"], "RETIRED")
        self.assertIsNone(current["preview_url"])

    def test_actual_website_inventory_validates_search_sort_views_and_exact_page_boundaries(self):
        for query in [
            {"view": "unknown"},
            {"mode": "unknown"},
            {"publication_status": "unknown"},
            {"search": "x" * 201},
            {"slug": "x" * 81},
            {"sort": "unknown"},
            {"direction": "sideways"},
            {"page": 0},
            {"page": 2147483648},
            {"page_size": 30},
        ]:
            with self.subTest(query=query):
                self.assertEqual(self.preview.admin_client.get("/api/websites", query_string=query).status_code, 400)
        self.assertEqual(
            self.record(search=self.preview.customer.access_code, sort="health_status", direction="asc")["slug"], self.preview.customer.slug
        )
        self.assertEqual(self.preview.admin_client.get("/api/websites?search=" + "x" * 200).json["total"], 0)
        self.assertEqual(self.preview.admin_client.get("/api/websites?page=2147483647").json["items"], [])
