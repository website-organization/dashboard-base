from copy import deepcopy
from unittest.mock import patch

from app.database import database
from app.models import WebsiteImageQuality, WebsitePresentationView
from app.presentation_assessment import presentation_policy
from app.source_function_inventory import inventory_digest
from app.source_function_receipt import source_function_receipt
from integration.presentation_fixture import presentation_fixture
from integration.support import IntegrationCase


class FailedPresentationCases(IntegrationCase):
    def setUp(self):
        presentation_fixture(self)
        self.plan = {"cases": []}
        self.inventory = {"source_sha256": inventory_digest(self.build.review["source"])}
        self.receipt = {
            **self.proof,
            "id": self.current["id"],
            "build_id": self.build.id,
            "page_index": self.page["source_page"],
            "source_sha256": self.inventory["source_sha256"],
            "plan_sha256": inventory_digest(self.plan),
            "checked_at": self.checked.isoformat(),
            "status": "FAILED",
            "error": "FUNCTION_VERIFICATION_FAILED",
        }

    def receive(self, proof):
        return source_function_receipt(proof, self.current, self.build.id, self.plan, self.inventory, self.page)

    def test_failed_native_check_retains_actual_owned_target_captures_and_stays_failed_without_a_visual_model_call(self):
        with patch("app.presentation_assessment.assess_source_functions") as model, self.assertRaisesRegex(ValueError, "fehlgeschlagen"):
            self.receive(deepcopy(self.receipt))
        model.assert_not_called()
        self.assertEqual(database.session.query(WebsitePresentationView).count(), 4)
        self.assertEqual(database.session.query(WebsiteImageQuality).filter_by(policy=presentation_policy).count(), 0)
        failure = self.build.review["failed_presentations"][0]
        self.assertEqual(failure["error"], "FUNCTION_VERIFICATION_FAILED")
        self.assertEqual(len(failure["captures"]), 4)
        self.assertNotIn("source_functions", self.build.review)
        with self.assertRaises(ValueError):
            self.receive(deepcopy(self.receipt))
        self.assertEqual(database.session.query(WebsitePresentationView).count(), 4)
        self.assertEqual(len(self.build.review["failed_presentations"]), 1)

    def test_foreign_plan_page_file_or_claimed_browser_assessment_never_enters_failed_capture_storage(self):
        for change in ["source", "plan", "path", "file", "assessment"]:
            proof = deepcopy(self.receipt)
            target = proof["views"][0]["presentation"][0]
            if change == "source":
                proof["source_sha256"] = "f" * 64
            elif change == "plan":
                proof["plan_sha256"] = "f" * 64
            elif change == "path":
                target["path"] = "foreign.html"
            elif change == "file":
                target["tiles"][0]["image"]["file"] = "foreign-1440-000.jpg"
            else:
                target["review"] = {"status": "PASSED"}
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.receive(proof)
            self.assertEqual(database.session.query(WebsitePresentationView).count(), 0)
        self.assertNotIn("failed_presentations", self.build.review)
