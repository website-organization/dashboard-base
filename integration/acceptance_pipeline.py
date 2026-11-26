from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.acceptance_contract import acceptance_ready, checks
from app.acceptance_gate import acceptance_gate_error
from app.acceptance_plan import prepare_acceptance_plan
from app.acceptance_report import acceptance_report, check_fingerprint, correction_feedback, digest, finish_check
from app.acceptance_static import check_built_sources, run_static_check
from app.agent_errors import CodexAuthenticationRequired, CodexTimeout, CodexUsageLimit
from app.agent_workspace import AgentWorkspace
from app.website_pipeline_state import complete_pipeline, next_pipeline_round, pipeline_phase
from app.website_validation import SiteValidationError


class Progress:
    def __init__(self):
        self.state = {"source": {"pages": [{"url": "https://example.org/", "text": ["Original"]}]}}
        self.state["function_planning"] = {"complete": True, "pages": {"0": {"cases": []}}}

    def save(self, stage, **values):
        self.state.update(stage=stage, **values)


class AcceptancePipelineCases(TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.workspace = AgentWorkspace(self.root, "own-acceptance")
        self.workspace.apply({"files": [{"path": "index.html", "content": "<p>Original</p>"}], "delete": []})
        self.progress = Progress()
        self.repository = SimpleNamespace(root=self.root)

    def test_failed_prerequisite_defers_dependents_and_collects_independent_findings(self):
        def fail():
            raise SiteValidationError({"step": "format", "issues": [{"path": "index.html", "code": "format-error"}]})

        self.assertIsNone(run_static_check(self.progress, self.workspace, self.repository, "formatting", fail))
        called = []
        self.assertIsNone(run_static_check(self.progress, self.workspace, self.repository, "lint", lambda: called.append(True)))
        self.assertEqual(called, [])
        run_static_check(self.progress, self.workspace, self.repository, "media", fail)
        report = acceptance_report(self.progress.state)
        self.assertEqual(report["checks"]["lint"]["waiting_for"], ["formatting"])
        self.assertEqual(len(correction_feedback(self.progress.state)["checks"]), 2)
        self.assertFalse(acceptance_ready(self.progress.state))
        self.progress.state["acceptance"]["checks"]["media"]["blocked_reason"] = "Previous temporary provider failure"
        run_static_check(self.progress, self.workspace, self.repository, "media", fail)
        self.assertNotIn("blocked_reason", self.progress.state["acceptance"]["checks"]["media"])

    def test_unchanged_results_reused_but_changed_dependencies_invalidate_descendants(self):
        called = []

        def passed():
            called.append(True)
            return {"formatting": "PASSED"}

        run_static_check(self.progress, self.workspace, self.repository, "formatting", passed)
        run_static_check(self.progress, self.workspace, self.repository, "formatting", passed)
        self.assertEqual(len(called), 1)
        report = acceptance_report(self.progress.state)
        for name in checks:
            report = finish_check(report, name, "PASSED", {})
        report["checks"]["content"]["status"] = "PENDING"
        report["checks"]["lint"]["status"] = "PENDING"
        self.progress.state["acceptance"] = report
        self.workspace.apply({"files": [{"path": "index.html", "content": "<p>Korrektur</p>"}], "delete": []})
        run_static_check(self.progress, self.workspace, self.repository, "formatting", passed)
        report = acceptance_report(self.progress.state)
        self.assertEqual(report["checks"]["browser"]["status"], "PENDING")
        self.assertEqual(report["checks"]["media"]["status"], "PASSED")
        self.assertEqual(len(called), 2)

    def test_binary_media_change_keeps_code_check_valid(self):
        first = {name: check_fingerprint(self.progress.state, self.workspace, name, {}) for name in ("lint", "content")}
        self.workspace.receive_media({"photo.png": b"new-own-media"})
        self.assertEqual(first["lint"], check_fingerprint(self.progress.state, self.workspace, "lint", {}))
        self.assertNotEqual(first["content"], check_fingerprint(self.progress.state, self.workspace, "content", {}))

    def test_semantic_failure_keeps_independent_artifact_and_browser_checks_available(self):
        self.progress.state["base_names"] = []
        self.repository.receive = lambda workspace: None
        self.repository.prepare = lambda: None
        self.repository.check_lint = lambda: {"lint": "PASSED"}
        broken = SiteValidationError({"step": "content", "issues": [{"path": "index.html", "code": "original-text-missing"}]})
        with (
            patch("app.acceptance_static.media_assets", return_value={"media": "PASSED"}),
            patch("app.acceptance_static.format_website", return_value={}),
            patch("app.acceptance_static.verify_prepared_text_files"),
            patch("app.acceptance_static.transferred_source", return_value={}),
            patch("app.acceptance_static.cached_resource_bindings", return_value=[]),
            patch("app.acceptance_static.check_source_preservation", side_effect=broken),
        ):
            results = check_built_sources(self.progress, self.workspace, self.repository)
        self.assertEqual(results["lint"], "PASSED")
        self.assertEqual(results["original_text"], "FAILED")
        report = acceptance_report(self.progress.state)
        self.assertEqual(report["checks"]["selective_build"]["waiting_for"], [])
        self.assertEqual(report["checks"]["content"]["status"], "FAILED")
        self.assertFalse(acceptance_ready(self.progress.state))

    def test_gate_requires_complete_plan_current_version_and_all_checks(self):
        publication = {"commit": "a" * 40, "sequence": 1, "source_tree": "b" * 40}
        artifact = {"identity": publication, "files": {"index.html": "d" * 64}}
        self.progress.state.update(validated_release=publication, validated_artifact=artifact)
        plan = prepare_acceptance_plan(self.progress, self.workspace)
        self.assertTrue(plan["complete"])
        self.progress.state["pipeline"] = {"round": 1}
        report = acceptance_report(self.progress.state)
        for name in checks:
            report = finish_check(report, name, "PASSED", publication)
        self.progress.state["acceptance"] = report
        build = SimpleNamespace(review=self.progress.state, update_request_id=None)
        self.assertIsNone(acceptance_gate_error(build, publication))
        self.assertIsNotNone(acceptance_gate_error(build, {**publication, "source_tree": "c" * 40}))
        self.progress.state["source"]["pages"][0]["text"] = ["Changed original"]
        self.assertIsNotNone(acceptance_gate_error(build, publication))
        report["plan"]["identity"]["original"] = digest(self.progress.state["source"])
        report["checks"]["browser"]["status"] = "PENDING"
        self.assertIsNotNone(acceptance_gate_error(build, publication))

    def test_round_state_survives_serialization_and_stops_unchanged_failure(self):
        import json

        for phase in range(5):
            pipeline_phase(self.progress, phase)
        saved = json.loads(json.dumps(self.progress.state))
        pipeline = next_pipeline_round(saved, {"issues": [{"code": "same-failure"}]})
        self.assertEqual(pipeline["round"], 2)
        self.assertEqual(pipeline["status"], "RUNNING")
        saved["pipeline"] = pipeline
        repeated = next_pipeline_round(saved, {"issues": [{"code": "same-failure"}]})
        self.assertEqual(repeated["status"], "BLOCKED")
        completed = complete_pipeline(self.progress.state)
        self.assertEqual(completed["status"], "PASSED")
        self.assertTrue(all(phase["status"] == "PASSED" for phase in completed["rounds"][0]["phases"].values()))

    def test_external_model_failures_remain_visible_as_concrete_blockers(self):
        for kind in (CodexAuthenticationRequired, CodexTimeout, CodexUsageLimit):
            with self.subTest(kind=kind.__name__):

                def unavailable(error_type=kind):
                    raise error_type("Own provider failure")

                run_static_check(self.progress, self.workspace, self.repository, "formatting", unavailable)
                entry = self.progress.state["acceptance"]["checks"]["formatting"]
                self.assertEqual(entry["blocked_reason"], kind.__name__ + ": Own provider failure")
