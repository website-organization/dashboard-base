from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from sqlalchemy import select

from app.build_review_metadata import build_review_metadata, reuse_review_metadata
from app.customer_inventory import list_customer_inventory
from app.database import database
from app.models import WebsiteBuild
from integration.inventory_fixtures import InventoryCase


class ReviewMetadataReadCases(TestCase):
    def test_metadata_is_loaded_once_per_build_and_read_scope_then_refreshed(self):
        build = SimpleNamespace(id=1, review_summary={"version": 1})

        @reuse_review_metadata
        def read():
            first = build_review_metadata(build)
            self.assertIs(build_review_metadata(build), first)
            return first

        with patch("app.build_review_metadata.load_build_review_metadata", side_effect=[{"value": 1}, {"value": 2}, {"value": 3}]) as load:
            self.assertEqual(read(), {"value": 1})
            self.assertEqual(load.call_count, 1)
            self.assertEqual(read(), {"value": 2})
            self.assertEqual(load.call_count, 2)
            self.assertEqual(build_review_metadata(build), {"value": 3})

    def test_exception_restores_unscoped_reads_and_changed_summary_is_not_reused(self):
        build = SimpleNamespace(id=1, review_summary={"version": 1})

        @reuse_review_metadata
        def failing():
            build_review_metadata(build)
            build.review_summary = {"version": 2}
            self.assertEqual(build_review_metadata(build), {"value": 2})
            raise ValueError("Own read failed")

        with patch("app.build_review_metadata.load_build_review_metadata", side_effect=[{"value": 1}, {"value": 2}, {"value": 3}]):
            with self.assertRaises(ValueError):
                failing()
            self.assertEqual(build_review_metadata(build), {"value": 3})


class CustomerReviewReuseCases(InventoryCase):
    def test_inventory_reuses_checked_review_for_visible_rows(self):
        contexts = {}
        for index in (1, 2):
            customer = self.customer(index, ordered=False)
            customer.preview_status = "REVIEW_PENDING"
            build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
            build.review_summary = {
                "independent_website": True,
                "checks": {"selective_build": "PASSED"},
                "source_functions_verified": True,
                "job_view": {"pipeline": {"status": "PASSED"}},
            }
            approval = {"can_approve": True, "status": "REVIEW_REQUIRED"}
            contexts[customer.slug] = (approval, customer, build, None, None)
        database.session.commit()
        with (
            self.application.test_request_context("/api/admin/customers?category=DEMO_REVIEW&page_size=10"),
            patch("app.customer_inventory.review_context", side_effect=lambda slug, **values: contexts[slug]) as review,
        ):
            result = list_customer_inventory()
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["counts"]["DEMO_REVIEW"], 2)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(review.call_count, 2)
        self.assertTrue(all(entry["approval"]["can_approve"] for entry in result["items"]))
