from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.acceptance_contract import acceptance_ready, checks
from app.acceptance_function_retry import function_retry_state
from app.acceptance_report import acceptance_report, finish_check
from app.agent_line_protocol import page_response
from app.agent_workspace import agent_workspace
from app.function_contract_cases import executable_contract_cases
from app.function_contracts import frozen_function_payload
from app.pipeline_round_actions import record_round_finding, run_round_action
from app.rebuild_plan_storage import rebuild_record
from app.shared_file_review import assess_shared_file, shared_file_identity
from app.source_errors import SourceUnavailable
from app.source_function_inventory import inventory_digest
from app.website_pipeline_state import initial_pipeline, pipeline_phase


class RecordedProgress:
    def __init__(self):
        self.state = {"pipeline": initial_pipeline()}

    def save(self, stage, **changes):
        self.state.update(changes)


class PipelineRoundContractCases(TestCase):
    def test_partial_candidate_is_retained_without_entry_page_or_style_gate(self):
        content = "<p>" + "a" * 160 + "</p>"
        response = page_response({"pages": {"pages/own.html": [content]}, "files": [], "delete": []}, ["index.html", "pages/own.html"])
        with agent_workspace("own-source") as workspace:
            workspace.apply(response)
            self.assertEqual((workspace.site / "pages/own.html").read_text(), content + "\n")
            self.assertNotIn("index.html", workspace.inventory())

    def test_unresolved_round_finding_prevents_admin_ready_even_when_all_checks_pass(self):
        report = acceptance_report({"pipeline": initial_pipeline()})
        report["plan"] = {"complete": True, "execution_ready": True, "checks": [{"id": name, "required": True} for name in checks]}
        for name in checks:
            report = finish_check(report, name, "PASSED", {})
        finding = {"phase": 0, "action": "capture", "feedback": {"issues": [{"code": "missing-original"}]}}
        self.assertTrue(acceptance_ready({"acceptance": report}))
        self.assertFalse(acceptance_ready({"acceptance": report, "round_findings": [finding]}))
        self.assertTrue(acceptance_ready({"acceptance": report, "round_findings": [{**finding, "resolved_by": "capture"}]}))

    def test_repeated_source_errors_remain_local_and_do_not_prevent_an_independent_action(self):
        progress = RecordedProgress()
        pipeline_phase(progress, 0)
        for _ in range(3):
            record_round_finding(progress, 0, "source_capture", SourceUnavailable("temporary failure"))
        self.assertFalse(any(entry["external"] for entry in progress.state["round_findings"]))
        self.assertEqual(run_round_action(progress, 0, "other_resource", lambda: "captured"), "captured")
        self.assertEqual(progress.state["pipeline"]["rounds"][-1]["phases"]["0"]["actions"][-1]["status"], "COMPLETED")

    def test_plan_failure_replans_only_its_own_page_and_clears_execution_failures(self):
        review = {
            "function_planning": {"pages": {"0": {}, "1": {}}, "page_inputs": {"0": "a", "1": "b"}},
            "function_execution": {"pages": {"0": {}, "1": {}}, "failures": {"contract:0": {"issues": [{"code": "FUNCTION_PLAN_INVALID"}]}}},
        }
        state = function_retry_state(review)
        self.assertEqual(set(state["function_planning"]["pages"]), {"1"})
        self.assertEqual(set(state["function_execution"]["pages"]), {"1"})
        self.assertEqual(state["function_execution"]["failures"], {})
        self.assertEqual(set(review["function_planning"]["pages"]), {"0", "1"})

    def test_runtime_reads_the_frozen_contract_without_planning_and_returns_an_independent_copy(self):
        plan, page = {"cases": []}, {"source_page": 0}
        payload = {"plan_sha256": inventory_digest(plan), "information": {"texts": ["own original"]}}
        review = {"function_contracts": {"0": {"payload": deepcopy(payload)}}}
        with patch("app.agent_assessment.assess_source_functions", side_effect=AssertionError("No planning during checks")):
            result = frozen_function_payload(review, plan, page)
        result["information"]["texts"].append("changed")
        self.assertEqual(review["function_contracts"]["0"]["payload"], payload)
        with self.assertRaises(ValueError):
            frozen_function_payload(review, {"cases": ["changed"]}, page)

    def test_shared_file_analysis_is_version_bound_and_has_no_separate_approval(self):
        entry = {"sha256": "a" * 64, "text": "p{color:red}", "final_url": "https://source.invalid/site.css", "content_type": "text/css"}
        analysis = {"groups": [{"ranges": [{"first": 0, "last": 0}], "effects": "Red paragraphs", "page_checks": "Actual contrast"}]}
        with patch("app.shared_file_review.assess_source_functions", return_value=analysis) as model:
            record = assess_shared_file(entry)
        self.assertEqual(model.call_count, 1)
        self.assertNotIn("review", record)
        self.assertEqual(record["identity"], shared_file_identity(entry))
        self.assertNotEqual(record["identity"], shared_file_identity({**entry, "text": "p{color:blue}"}))

    def test_missing_download_contract_blocks_only_its_case_and_preserves_an_independent_form_case(self):
        payload = {
            "cases": [
                {"id": "download", "path": "index.html", "steps": [{"kind": "download", "value": "p0:control0"}]},
                {"id": "form", "path": "index.html", "steps": [{"kind": "form", "value": "p0:form0"}]},
            ],
            "forms": [{"id": "p0:form0", "case_id": "form"}],
        }
        findings = []
        executable_contract_cases(payload, findings)
        self.assertEqual(payload["blocked_cases"], ["download"])
        self.assertEqual(payload["forms"], [{"id": "p0:form0", "case_id": "form"}])
        self.assertEqual(findings[0]["case"], "download")

    def test_planning_record_preserves_the_proposal_without_running_quality_approval(self):
        context = {"page_index": 0, "groups": []}
        plan = {
            "page_index": 0,
            "overview": "Own proposal",
            "layout": "Own layout",
            "improvements": [],
            "groups": [],
            "overrides": [],
            "capabilities": [],
            "findings": [],
            "blockers": [],
        }
        with patch("app.agent_assessment.assess_source_functions", side_effect=AssertionError("No early quality gate")):
            record = rebuild_record(plan, context)
        self.assertEqual(record["status"], "PLANNED")
        self.assertIsNone(record["review"])
