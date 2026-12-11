from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase

from app.pipeline_round_actions import finish_pipeline_phase
from app.website_planning_finding_records import record_planning_findings


class DesignPhaseStatusCases(TestCase):
    def progress(self, phase=5):
        state = {
            "independent_website": True,
            "pipeline": {"round": 1, "policy": 6, "rounds": [{"phases": {str(phase): {"status": "RUNNING", "actions": []}}}]},
            "website_planning": {"DESIGN": {"status": "COMPLETED", "data": {"summary": "Own complete plan"}}},
        }
        progress = SimpleNamespace(state=state)
        progress.save = lambda stage, **values: state.update(stage=stage, **deepcopy(values))
        return progress

    def test_complete_design_retains_open_findings_without_failing_the_phase(self):
        progress = self.progress()
        finding = {
            "owner": "DESIGN",
            "page_id": None,
            "status": "OPEN",
            "subject": "Own portraits",
            "reason": "Own two portraits not inspected",
            "next_action": "Own inspect portraits",
        }
        record_planning_findings(progress, "DESIGN", [finding])
        issues = progress.state["round_findings"][0]["feedback"]["issues"]
        progress.state["phase_results"] = {"1": {"5": {"findings": deepcopy(issues)}}}
        before = deepcopy(progress.state["website_planning_findings"])
        finish_pipeline_phase(progress, 5)
        self.assertEqual(progress.state["pipeline"]["rounds"][0]["phases"]["5"]["status"], "PASSED")
        self.assertEqual(progress.state["website_planning_findings"], before)
        self.assertEqual(progress.state["phase_results"]["1"]["5"]["findings"], issues)

    def test_execution_errors_still_fail_design_and_mapping_findings_keep_existing_status(self):
        for phase in [5, 6]:
            progress = self.progress(phase)
            issue = {"code": "phase_execution-failed", "message": "Own malformed response"}
            if phase == 6:
                issue.update(reported_by="MAPPING", owner="MAPPING", status="OPEN")
            progress.state["round_findings"] = [{"phase": phase, "feedback": {"issues": [issue]}}]
            finish_pipeline_phase(progress, phase)
            self.assertEqual(progress.state["pipeline"]["rounds"][0]["phases"][str(phase)]["status"], "FAILED")

    def test_completed_mapping_retains_content_findings_without_failing_the_phase(self):
        progress = self.progress(6)
        finding = {
            "owner": "MAPPING",
            "page_id": None,
            "status": "OPEN",
            "subject": "Unbelegte Langform",
            "reason": "Original enthält nur das Kürzel",
            "next_action": "Originalbezeichnung erhalten",
        }
        record_planning_findings(progress, "MAPPING", [finding])
        issues = progress.state["round_findings"][0]["feedback"]["issues"]
        progress.state["phase_results"] = {"1": {"6": {"findings": deepcopy(issues)}}}
        finish_pipeline_phase(progress, 6)
        self.assertEqual(progress.state["pipeline"]["rounds"][0]["phases"]["6"]["status"], "PASSED")
        self.assertEqual(progress.state["phase_results"]["1"]["6"]["findings"], issues)
