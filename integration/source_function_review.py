from unittest.mock import patch

from app.database import database
from app.preview_approval_state import review_context
from app.test_cases.source_function_review import own_function_review
from app.website_preview import PreviewUnavailable, check_preview
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualSourceFunctionReviewCases(IntegrationCase):
    def test_missing_or_stale_automatic_proof_keeps_customer_in_preparation_and_admin_approval_locked(self):
        selected = ready_preview(self)
        template, _ = own_function_review()
        proof = template.pop("source_functions")
        template["source_tree"] = selected.publication["source_tree"]
        proof.update(build_id=selected.build.id, **{name: selected.publication[name] for name in ["commit", "sequence", "source_tree"]})
        review = {**selected.build.review, **template}
        review.pop("manual_approval")
        selected.build.review = review
        selected.customer.preview_status = "PENDING"
        database.session.commit()
        payload = {"build_id": selected.build.id}
        with (
            patch("app.website_health.collect_site_health", return_value={"status": "PASSED", "failures": []}),
            self.assertRaises(PreviewUnavailable),
        ):
            check_preview(payload)
        self.assertEqual(selected.build.review["preview"]["status"], "FUNCTIONS_PENDING")
        self.assertEqual(selected.customer.preview_status, "PENDING")
        self.assertFalse(review_context(selected.customer.slug)[0]["can_approve"])
        response = selected.admin_client.get("/api/admin/customers/" + selected.customer.access_code)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["category"], "DEMO_PREPARING")
        selected.build.review = {**selected.build.review, "source_functions": proof}
        database.session.commit()
        with patch("app.website_health.collect_site_health", return_value={"status": "PASSED", "failures": []}):
            check_preview(payload)
        self.assertEqual(selected.customer.preview_status, "REVIEW_PENDING")
        self.assertNotIn("function_error", selected.build.review["preview"])
        self.assertTrue(review_context(selected.customer.slug)[0]["can_approve"])
        response = selected.admin_client.get("/api/admin/customers/" + selected.customer.access_code)
        self.assertEqual(response.json["category"], "DEMO_REVIEW")
        proof["source_tree"] = "f" * 40
        selected.build.review = {**selected.build.review, "source_functions": proof}
        database.session.commit()
        self.assertFalse(review_context(selected.customer.slug)[0]["can_approve"])
        response = selected.admin_client.get("/api/admin/customers/" + selected.customer.access_code)
        self.assertEqual(response.json["category"], "DEMO_PREPARING")
