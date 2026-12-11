from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase

from app.inspection_prerequisites import InspectionNotCheckable, uncheckable_inspection
from app.website_browser_failures import browser_page_failures
from app.website_browser_forms import bind_browser_forms
from app.website_browser_plan import browser_plan_elements
from app.website_browser_samples import browser_image_groups
from app.website_generation_recovery import reconcile_generation_errors
from app.website_inspection_response import include_browser_findings
from app.website_inspection_stages import prepare_inspection_result
from app.website_inspection_status import inspection_execution_status


class InspectionRecoveryCases(TestCase):
    def test_missing_original_contract_is_not_a_website_failure_but_known_errors_survive(self):
        program = {"cases": [{"id": "contact", "steps": [{"kind": "form", "value": "missing-original"}]}]}
        with self.assertRaises(InspectionNotCheckable) as caught:
            bind_browser_forms(program, {})
        result = uncheckable_inspection(caught.exception, [])
        areas = {"capture": {"status": "PASSED"}, "mapping": {"status": "FAILED"}, "implementation": result}
        self.assertEqual(result["status"], "NOT_CHECKABLE")
        self.assertTrue(result["notes"])
        self.assertEqual(inspection_execution_status(areas), "COMPLETED")
        partial = {"findings": [{"status": "OPEN", "problem": "Tatsächlich falscher Formularinhalt"}]}
        result = uncheckable_inspection(caught.exception, [], partial)
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["errors"], partial["findings"])
        result = uncheckable_inspection(caught.exception, [], {"errors": [{"problem": "Bereits nachgewiesener Browserfehler"}]})
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["errors"][0]["problem"], "Bereits nachgewiesener Browserfehler")
        areas["implementation"] = {"status": "BLOCKED", "execution_errors": [{"problem": "Browserprozess abgestürzt"}]}
        self.assertEqual(inspection_execution_status(areas), "FAILED")

    def test_mobile_layout_finding_preserves_passing_cases_and_completes_the_phase(self):
        path = "/terminvereinbarung.html"
        image = {"sha256": "a" * 64}
        tile = {"top": 0, "image": image}
        desktop = {"width": 1440, "cases": [], "presentation": None, "errors": []}
        case = {"result": {"id": "button", "status": "PASSED"}, "image": image, "viewport": {"width": 390, "height": 1000}, "text": "Termin"}
        presentation = {"path": path, "height": 2338, "viewport_height": 1095, "layout_width": 427, "sampled": True, "tiles": [tile]}
        mobile = {"width": 390, "presentation": presentation, "cases": [case], "errors": ["INSPECTION_LAYOUT_FAILED"]}
        proof = {"path": path, "views": [desktop, mobile]}
        page = {"path": path, "program": {"cases": [{"id": "button", "widths": [390], "description": "Termin wählen"}]}, "proof": proof}
        observed, images = next(browser_image_groups(proof))
        self.assertEqual((observed["viewport"], images), (case["viewport"], [image]))
        desktop["presentation"] = {"path": path, "height": 1000, "viewport_height": 1000, "tiles": [tile]}
        page["findings"], execution = browser_page_failures(page, "termin")
        self.assertEqual(execution, [])
        self.assertEqual([entry["element_ids"] for entry in page["findings"]], [["termin:layout:390"]])
        elements = browser_plan_elements({"termin": page}, [])
        passed = {"message": "Button bedienbar", "evidence": case["text"], "element_ids": ["termin:button", "termin:layout:390"]}
        candidate = {"reviewed_element_ids": ["termin:button"], "findings": [], "interesting": [], "notes": [passed]}
        findings = []
        candidate = include_browser_findings(findings, page["findings"], candidate)
        area = prepare_inspection_result({"findings": findings, "execution_errors": execution}, elements, candidate)
        self.assertEqual(area["errors"], page["findings"])
        self.assertEqual(area["notes"][0]["element_ids"], ["termin:button"])
        areas = {"capture": {"status": "PASSED"}, "mapping": {"status": "PASSED"}, "implementation": area}
        self.assertEqual(inspection_execution_status(areas), "COMPLETED")
        mobile.update(presentation=None, errors=["INSPECTION_OVERVIEW_FAILED"])
        findings, area["execution_errors"] = browser_page_failures(page, "termin")
        self.assertEqual(findings, [])
        self.assertEqual([error["element_ids"] for error in area["execution_errors"]], [[]])
        self.assertEqual(inspection_execution_status(areas), "FAILED")

    def test_successful_retry_removes_obsolete_errors_without_erasing_other_phases(self):
        old = {"code": "implementation-failed", "page_id": "contact", "message": "Alter Fehler"}
        findings = [
            {"phase": 2, "action": "generation", "feedback": {"issues": [old]}},
            {"phase": 9, "action": "source_media", "feedback": {"issues": [{"message": "Andere Phase"}]}},
        ]
        state = {
            "stage": "GENERATING",
            "pipeline": {"round": 1, "rounds": [{"phases": {"2": {"status": "FAILED"}}}]},
            "round_findings": findings,
            "phase_results": {"1": {"0": {"untouched": True}, "2": {"findings": [old]}}},
        }
        progress = SimpleNamespace(state=deepcopy(state))
        progress.save = lambda stage, **values: progress.state.update(stage=stage, **values)
        scoped = SimpleNamespace(progress=progress, state={"pipeline": state["pipeline"]})
        generation = {"completed": ["contact"], "goals": {"contact": {"status": "COMPLETED"}}}
        reconcile_generation_errors(scoped, generation)
        self.assertEqual(progress.state["round_findings"], [findings[1]])
        self.assertEqual(progress.state["phase_results"]["1"]["0"], {"untouched": True})
        self.assertEqual(progress.state["phase_results"]["1"]["2"]["findings"], [])
        self.assertEqual(progress.state["pipeline"]["rounds"][-1]["phases"]["2"]["status"], "PASSED")
