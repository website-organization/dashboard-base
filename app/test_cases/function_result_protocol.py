from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest import TestCase

from app.function_case_failure import failed_case_expectation
from app.function_result_protocol import function_view_checks, validate_function_results
from app.source_function_inventory import inventory_digest
from app.source_function_receipt import source_function_receipt
from app.test_cases.function_case_protocol import function_case
from app.website_validation import SiteValidationError


class FunctionResultProtocolCases(TestCase):
    def setUp(self):
        self.page = {"path": "index.html", "capabilities": [{"id": "p0:control0", "kind": "CONTROL"}]}
        self.inventory = {"source_sha256": "a" * 64, "capture_complete": True, "pages": [self.page]}
        self.plan = {
            "capabilities": [{"id": "p0:control0", "status": "CASES_REQUIRED", "reason": "Originalberechnung", "case_ids": ["calculate"]}],
            "cases": [function_case()],
        }
        result = {"id": "calculate", "status": "PASSED", "completed_steps": 3, "failed_step": None, "error": None, "duration_ms": 250}
        self.proof = {
            "source_sha256": self.inventory["source_sha256"],
            "plan_sha256": inventory_digest(self.plan),
            "views": [{"width": width, "cases": [deepcopy(result)], "checks": dict(function_view_checks)} for width in [1440, 390]],
        }

    def test_function_proof_rejects_stale_plans_missing_views_foreign_cases_and_unexecuted_success(self):
        self.assertEqual(validate_function_results(self.proof, self.plan, self.inventory, self.page)["status"], "PASSED")
        for change in [
            "source",
            "plan",
            "missing_view",
            "duplicate_view",
            "missing_case",
            "foreign_case",
            "unexecuted",
            "presentation",
            "information",
        ]:
            proof = deepcopy(self.proof)
            with self.subTest(change=change):
                if change in {"source", "plan"}:
                    proof[change + "_sha256"] = "b" * 64
                elif change == "missing_view":
                    proof["views"].pop()
                elif change == "duplicate_view":
                    proof["views"][1]["width"] = 1440
                elif change == "missing_case":
                    proof["views"][1]["cases"] = []
                elif change == "foreign_case":
                    proof["views"][1]["cases"][0]["id"] = "foreign"
                elif change == "presentation":
                    proof["views"][1]["checks"]["resources"] = "FAILED"
                elif change == "information":
                    proof["views"][1]["checks"].pop("information")
                else:
                    proof["views"][1]["cases"][0]["completed_steps"] = 2
                with self.assertRaises(ValueError):
                    validate_function_results(proof, self.plan, self.inventory, self.page)

    def test_actual_failed_cases_and_incomplete_original_capture_remain_failed_instead_of_green(self):
        result = self.proof["views"][1]["cases"][0]
        result.update(status="FAILED", completed_steps=2, failed_step=2, error="FUNCTION_EXPECTATION_FAILED")
        checked = validate_function_results(self.proof, self.plan, self.inventory, self.page)
        self.assertIn("Prüfschritt 3", failed_case_expectation(result, {"calculate": self.plan["cases"][0]}))
        self.assertEqual(checked["status"], "FAILED")
        self.assertEqual(checked["failures"], [{"width": 390, "case": "calculate", "step": 2, "error": "FUNCTION_EXPECTATION_FAILED"}])
        current = {"id": "a" * 32, "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat()}
        receipt = {
            **self.proof,
            "id": current["id"],
            "build_id": 1,
            "page_index": 0,
            "status": "FAILED",
            "error": "FUNCTION_VERIFICATION_FAILED",
            "checked_at": datetime.now(UTC).isoformat(),
        }
        with self.assertRaises(SiteValidationError) as failure:
            source_function_receipt(receipt, current, 1, self.plan, self.inventory, {**self.page, "source_page": 0})
        self.assertRegex(failure.exception.feedback["issues"][0]["message"], r"calculate \(390px\): FUNCTION_EXPECTATION_FAILED")
        view = receipt["views"][0]
        view["checks"]["information"] = "FAILED"
        view["information_error"] = "FUNCTION_PRESENTATION_CHANGED_DURING_CAPTURE"
        with self.assertRaises(SiteValidationError) as failure:
            source_function_receipt(receipt, current, 1, self.plan, self.inventory, {**self.page, "source_page": 0})
        self.assertRegex(failure.exception.feedback["issues"][0]["message"], r"FUNCTION_PRESENTATION_CHANGED_DURING_CAPTURE \(1440px\)")
        view["information_geometry"] = {
            "path": "index.html",
            "expected_top": 0,
            "actual_top": 0,
            "expected_height": 1778,
            "actual_height": 1794,
            "expected_width": 1440,
            "actual_width": 1440,
        }
        with self.assertRaises(SiteValidationError) as failure:
            source_function_receipt(receipt, current, 1, self.plan, self.inventory, {**self.page, "source_page": 0})
        self.assertRegex(failure.exception.feedback["issues"][0]["message"], r"index.html; Höhe 1778→1794")
        view["information_geometry"]["path"] = "Injected arbitrary path"
        with self.assertRaises(SiteValidationError) as failure:
            source_function_receipt(receipt, current, 1, self.plan, self.inventory, {**self.page, "source_page": 0})
        self.assertNotIn("Injected", str(failure.exception.feedback))
        view.pop("information_geometry")
        for reason in ["Injected arbitrary diagnostic", "FUNCTION_" + "X" * 61, None]:
            view["information_error"] = reason
            with self.assertRaises(SiteValidationError) as failure:
                source_function_receipt(receipt, current, 1, self.plan, self.inventory, {**self.page, "source_page": 0})
            self.assertNotIn("Injected", str(failure.exception.feedback))
        view["checks"]["information"] = "PASSED"
        view.pop("information_error")
        result.update(status="PASSED", completed_steps=3, failed_step=None, error=None)
        self.inventory["capture_complete"] = False
        self.assertEqual(validate_function_results(self.proof, self.plan, self.inventory, self.page)["status"], "FAILED")

    def test_unsupported_capability_blocks_success_even_when_all_present_browser_cases_pass(self):
        self.plan["capabilities"].append({"id": "p0:script0", "status": "UNSUPPORTED", "reason": "Ungeprüfte Kartenfunktion", "case_ids": []})
        self.page["capabilities"].append({"id": "p0:script0", "kind": "SCRIPT", "source": {"text": None}})
        self.proof["plan_sha256"] = inventory_digest(self.plan)
        checked = validate_function_results(self.proof, self.plan, self.inventory, self.page)
        self.assertEqual((checked["status"], checked["unsupported"]), ("FAILED", ["p0:script0"]))
