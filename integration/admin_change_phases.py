import json
from copy import deepcopy
from unittest.mock import patch

from app.admin_change_workflow import admin_workflow_error
from app.build_artifact_layout import build_artifact_directory
from app.build_progress import BuildProgress
from app.database import database
from app.job_acceptance_report import job_acceptance_report
from app.job_action_required import JobActionRequired
from app.job_admin_change import public_admin_phase
from app.job_deletion import delete_generation_job
from app.job_media_preparation import media_preparation_image
from app.lead_git_repository import LeadGitRepository
from app.website_phase_retry_files import clean_phase_retry_files
from app.website_phase_retry_state import reset_phase_results
from app.website_pipeline_phases import phase_order
from app.website_project_results import project_phase_directory
from integration.admin_change_phase_fixtures import AdminChangePhaseCase


class ActualAdminChangePhaseCases(AdminChangePhaseCase):
    def test_new_admin_build_progress_initializes_design_first_with_new_policy(self):
        self.build.review = None
        database.session.commit()
        brief = {**self.progress.brief, "admin_change_job_id": self.job.id}
        with patch("app.build_progress.build_context", return_value=(self.build.id, brief)):
            progress = BuildProgress({"build_id": self.build.id})
        self.assertEqual(progress.state["pipeline"]["policy"], 8)
        self.assertEqual(progress.state["pipeline"]["phase"], 5)
        pending = public_admin_phase(self.build, progress.state, 5)
        self.assertEqual(pending["admin_instruction"], self.progress.brief["requested_changes"])

    def test_deleting_new_workflow_restores_code_and_media_before_design(self):
        self.run_workflow()
        response = self.admin_client.delete(f"/api/jobs/{self.job.id}", headers=self.headers)
        self.assertEqual(response.status_code, 202, response.json)
        delete_generation_job(self.job.id)
        self.assertEqual((self.site / "original.png").read_bytes(), self.original)
        self.assertEqual((self.site / "first.css").read_text(), "h1 { color: blue; }\n")
        self.assertFalse((self.site / "first.webp").exists())
        self.assertFalse((self.site / "second.webp").exists())

    def test_failed_media_phase_blocks_implementation_and_keeps_originals(self):
        with patch.object(self, "medium", side_effect=ValueError("Own media failure")), self.assertRaises(JobActionRequired):
            self.run_workflow()
        self.assertEqual(self.progress.state["pipeline"]["status"], "FAILED")
        self.assertEqual(self.progress.state["pipeline"]["rounds"][0]["phases"]["9"]["status"], "FAILED")
        self.assertEqual(self.maximum["code"], 0)
        self.assertEqual([name for name, _ in self.seen], ["design", "plan"])
        self.assertEqual((self.site / "original.png").read_bytes(), self.original)
        self.assertNotIn("prepared_media_bindings", self.progress.state)

    def test_six_phases_pass_design_to_planning_and_prepared_media_to_parallel_code_goals(self):
        self.run_workflow()
        state = self.progress.state
        self.assertEqual(phase_order(state["pipeline"]), (5, 0, 9, 2, 7, 4))
        phases = state["pipeline"]["rounds"][0]["phases"]
        self.assertEqual(list(phases), ["5", "0", "9", "2", "7", "4"])
        self.assertEqual([phases[str(index)]["status"] for index in (5, 0, 9, 2, 7, 4)], ["PASSED"] * 5 + ["COMPLETED"])
        self.assertIsNone(admin_workflow_error(state))
        self.assertEqual(self.seen[1][1]["design"], self.design)
        self.assertEqual([name for name, _ in self.seen], ["design", "plan", "inspect"])
        self.assertEqual(set(self.seen[-1][1]), {"admin_instruction", "git_diff", "question"})
        self.assertIn("first.webp", self.seen[-1][1]["git_diff"])
        self.assertEqual(self.maximum, {"media": 2, "code": 2})
        self.assertEqual((self.site / "original.png").read_bytes(), self.original)
        self.assertEqual(state["media_preparation"]["model"], "gpt-6.1-terra")
        for binding in state["prepared_media_bindings"]:
            self.assertTrue((self.site / binding["approved_path"]).is_file())
        directory = build_artifact_directory(self.build.id)
        manifest = json.loads((directory / "manifest.json").read_text())
        self.assertEqual(set(manifest["phases"]["1"]), {str(index) for index in range(1, 7)})
        for phase in phase_order(state["pipeline"]):
            self.assertTrue((project_phase_directory(directory, 1, phase, 8) / "ergebnis.json").is_file())
            self.assertIn(f"1:{phase}", state["lead_git"]["before"])
            self.assertIn(f"1:{phase}", state["lead_git"]["after"])
        report = job_acceptance_report(self.build, state)
        records = report["rounds"][0]["phases"]
        self.assertEqual(records["5"]["admin_change"]["admin_instruction"], self.progress.brief["requested_changes"])
        self.assertIn("self_review", records["5"]["admin_change"]["design"])
        self.assertEqual(len(records["0"]["admin_change"]["media_goals"]), 2)
        self.assertEqual(len(records["9"]["media_preparation"]), 2)
        for identifier, record in state["media_preparation"]["media"].items():
            content, mime = media_preparation_image(self.build.id, identifier, record["approved"]["id"])
            self.assertEqual(mime, "image/webp")
            self.assertTrue(content)

    def test_no_media_orders_finish_without_model_work_and_retain_text_design(self):
        self.plan["media_goals"] = []
        for goal in self.plan["goals"]:
            goal["media_ids"] = []
        self.run_workflow()
        self.assertEqual(self.maximum["media"], 0)
        self.assertEqual(self.progress.state["media_preparation"]["media"], {})
        self.assertEqual(self.progress.state["prepared_media_bindings"], [])
        self.assertEqual(self.progress.state["pipeline"]["status"], "PASSED")

    def test_retry_uses_admin_order_and_preserves_only_prior_design_plan_media_and_code_results(self):
        self.run_workflow()
        baseline = deepcopy(self.progress.state)
        order = phase_order(baseline["pipeline"])
        for index, phase in enumerate(order):
            with self.subTest(phase=phase):
                state = reset_phase_results(baseline, 1, phase, "2026-12-07T10:00:00+00:00")
                self.assertEqual(set(state["phase_results"]["1"]), {str(key) for key in order[:index]})
                self.assertEqual("design" in state["admin_change"], index > 0)
                self.assertEqual("plan" in state["admin_change"], index > 1)
                self.assertEqual("prepared_media_bindings" in state, index > 2)
                self.assertEqual("goals" in state["admin_change"], index > 3)
                self.assertNotIn("inspection", state["admin_change"])
        state = reset_phase_results(baseline, 1, 0, "2026-12-07T10:00:00+00:00")
        checkpoint = baseline["lead_git"]["before"]["1:0"]
        state["phase_retry_cleanup"]["git_commit"] = checkpoint
        self.progress.state = state
        self.progress.save("REPAIR_PENDING")
        clean_phase_retry_files(self.progress)
        self.assertEqual(self.progress.state["admin_change"]["design"], self.design)
        self.assertNotIn("plan", self.progress.state["admin_change"])
        self.assertFalse((self.site / "first.webp").exists())
        with LeadGitRepository(self.site.parent.parent).locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), checkpoint)
        self.run_workflow()
        self.assertEqual([name for name, _ in self.seen].count("design"), 1)
        self.assertEqual([name for name, _ in self.seen].count("plan"), 2)
        self.assertIsNone(admin_workflow_error(self.progress.state))

    def test_existing_four_phase_policy_keeps_its_order_and_gate(self):
        legacy = {"pipeline": {"policy": 7, "status": "PASSED", "rounds": [{"phases": {}}]}, "admin_change_ready": True}
        for phase in (0, 2, 7):
            legacy["pipeline"]["rounds"][0]["phases"][str(phase)] = {"status": "PASSED"}
        legacy["pipeline"]["rounds"][0]["phases"]["4"] = {"status": "COMPLETED"}
        self.assertEqual(phase_order(legacy["pipeline"]), (0, 2, 7, 4))
        self.assertIsNone(admin_workflow_error(legacy))
