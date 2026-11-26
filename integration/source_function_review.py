import json
import os
from datetime import UTC, datetime
from unittest.mock import patch

from app.database import database
from app.job_deferred import JobDeferred
from app.preview_approval_state import review_context
from app.source_function_access import valid_source_function_authorization
from app.test_cases.source_function_review import own_function_review
from app.website_preview import PreviewUnavailable, check_preview
from integration.acceptance_fixtures import verified_acceptance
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
        review["rebuild_plan_policy"] = 1
        planning = patch("app.source_function_review.validate_completed_rebuild_plan")
        planning.start()
        self.addCleanup(planning.stop)
        review["checks"] = {**review["checks"], "original_runtime_links": "PENDING"}
        review["acceptance"] = verified_acceptance(review, selected.publication)
        review.pop("manual_approval")
        selected.build.review = review
        selected.customer.preview_status = "PENDING"
        database.session.commit()
        payload = {"build_id": selected.build.id}
        requests, responses = self.directory / "browser-requests", self.directory / "browser-responses"
        requests.mkdir(mode=0o770)
        responses.mkdir(mode=0o770)
        self.application.config.update(MOCK_BROWSER_REQUESTS=str(requests), MOCK_BROWSER_RESPONSES=str(responses), MOCK_BROWSER_UID=os.geteuid())
        with (
            patch("app.website_health.collect_site_health") as external,
            self.assertRaises(JobDeferred) as waiting,
        ):
            check_preview(payload)
        self.assertEqual(waiting.exception.reason, "SOURCE_FUNCTIONS_PENDING")
        external.assert_not_called()
        self.assertEqual(selected.build.review["preview"]["status"], "FUNCTIONS_PENDING")
        self.assertEqual(selected.customer.preview_status, "PENDING")
        self.assertEqual(selected.build.review["checks"]["original_runtime_links"], "PENDING")
        self.assertFalse(review_context(selected.customer.slug)[0]["can_approve"])
        response = selected.admin_client.get("/api/admin/customers/" + selected.customer.access_code)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["category"], "DEMO_PREPARING")
        current = selected.build.review["function_execution"]["current"]
        request = json.loads((requests / (current["id"] + ".json")).read_text())
        grant = request["authorization"].removeprefix("Functions ")
        self.assertTrue(valid_source_function_authorization(selected.customer, selected.publication, grant))
        modified = (requests / (current["id"] + ".json")).stat().st_mtime_ns
        with self.assertRaises(JobDeferred):
            check_preview(payload)
        self.assertEqual(selected.build.review["function_execution"]["current"]["id"], current["id"])
        self.assertEqual((requests / (current["id"] + ".json")).stat().st_mtime_ns, modified)
        receipt = {
            "id": current["id"],
            "build_id": selected.build.id,
            "page_index": 0,
            **proof["pages"]["0"],
            "status": "PASSED",
            "error": None,
            "checked_at": datetime.now(UTC).isoformat(),
        }
        receipt["views"] = receipt["views"][:1]
        path = responses / (current["id"] + ".json")
        path.write_text(json.dumps(receipt))
        path.chmod(0o640)
        with self.assertRaises(PreviewUnavailable):
            check_preview(payload)
        self.assertEqual(selected.customer.preview_status, "PENDING")
        self.assertFalse(valid_source_function_authorization(selected.customer, selected.publication, grant))
        with self.assertRaises(JobDeferred):
            check_preview(payload)
        current = selected.build.review["function_execution"]["current"]
        receipt.update(id=current["id"], views=proof["pages"]["0"]["views"], checked_at=datetime.now(UTC).isoformat())
        path = responses / (current["id"] + ".json")
        path.write_text(json.dumps(receipt))
        path.chmod(0o640)
        with patch("app.website_health.collect_site_health", return_value={"status": "PASSED", "failures": []}):
            check_preview(payload)
        self.assertEqual(selected.customer.preview_status, "REVIEW_PENDING")
        self.assertEqual(selected.build.review["checks"]["original_runtime_links"], "PASSED")
        self.assertNotIn("function_error", selected.build.review["preview"])
        self.assertIsNone(selected.build.review["function_execution"]["current"])
        self.assertFalse((requests / (current["id"] + ".json")).exists())
        self.assertFalse((requests / (current["id"] + ".functions")).exists())
        self.assertTrue(review_context(selected.customer.slug)[0]["can_approve"])
        response = selected.admin_client.get("/api/admin/customers/" + selected.customer.access_code)
        self.assertEqual(response.json["category"], "DEMO_REVIEW")
        completed_checks = selected.build.review["checks"]
        for pending_status in ["PENDING", "UNKNOWN"]:
            selected.build.review = {**selected.build.review, "checks": {**completed_checks, "original_runtime_links": pending_status}}
            database.session.commit()
            self.assertFalse(review_context(selected.customer.slug)[0]["can_approve"])
            response = selected.admin_client.get("/api/admin/customers/" + selected.customer.access_code)
            self.assertEqual(response.json["category"], "DEMO_PREPARING")
        selected.build.review = {**selected.build.review, "checks": completed_checks}
        proof = {**selected.build.review["source_functions"], "source_tree": "f" * 40}
        selected.build.review = {**selected.build.review, "source_functions": proof}
        database.session.commit()
        self.assertFalse(review_context(selected.customer.slug)[0]["can_approve"])
        response = selected.admin_client.get("/api/admin/customers/" + selected.customer.access_code)
        self.assertEqual(response.json["category"], "DEMO_PREPARING")
