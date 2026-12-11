from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase

from app.inspection_prerequisites import InspectionNotCheckable, uncheckable_inspection
from app.website_browser_forms import bind_browser_forms
from app.website_generation_recovery import reconcile_generation_errors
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
