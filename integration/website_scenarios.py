from copy import deepcopy

from sqlalchemy import select
from werkzeug.exceptions import BadRequest, Conflict, Forbidden

from app.database import database
from app.mock_run_state import begin_mock_run, owned_run_site, save_mock_step
from app.mock_step_plan import case_step_plan
from app.mock_step_runtime import start_case_step
from app.models import AuditLog, Customer, Job, MockRun, MockRunSite
from integration.website_scenario_fixtures import WebsiteScenarioCase


class ActualWebsiteScenarioCases(WebsiteScenarioCase):
    def test_short_scenario_real_worker_owns_cancel_cleanup_and_leaves_next_scenario_unstarted(self):
        for index, scenario in enumerate(["website-preview-flow", "website-update-flow"]):
            with self.subTest(scenario=scenario):
                parent = self.tick(self.begin([scenario, "lead-flow"], f"{index:032x}"))
                run = self.child(parent, scenario)
                job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
                cases = list(database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)))
                self.assertEqual(run.report["scenario"], scenario)
                self.assertEqual([case.report["scenario"] for case in cases], [scenario, scenario])
                detail = self.admin_client.get("/api/e2e-tests/runs/website-" + run.id).json
                self.assertEqual(detail["summary"]["progress"]["total"], 9 if index == 0 else 15)
                self.admin_client.post(f"/api/e2e-tests/sequences/{parent.id}/cancel", json={"confirmed": True}, headers=self.headers)
                parent = self.tick(parent)
                self.assertEqual((parent.payload["status"], self.child(parent, scenario).status), ("CANCELLING", "RESETTING"))
                for _ in range(6):
                    self.tick(job)
                    database.session.refresh(run)
                    if run.active_slot is None:
                        break
                self.assertEqual((run.active_slot, run.error, run.report["cleanup_step"][0]["status"]), (None, "ADMIN_CANCELLED", "PASSED"))
                parent = self.tick(self.tick(parent))
                self.assertEqual([result["status"] for result in parent.payload["results"]], ["CANCELLED", "SKIPPED"])
                self.assertIsNone(self.child(parent, "lead-flow"))
                self.assertEqual(database.session.query(Customer).count(), 0)
                history = self.get_history(scenario=scenario)
                self.assertEqual([(row["id"], row["status"]) for row in history["items"]], [("website-" + run.id, "CANCELLED")])
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MOCK_CASE_RESET").count(), 4)

    def test_scenario_request_replay_requires_same_admin_and_plan_without_creating_second_run(self):
        run = begin_mock_run(self.admin.id, "a" * 32, scenario="website-preview-flow")
        self.assertEqual(begin_mock_run(self.admin.id, "a" * 32, scenario="website-preview-flow").id, run.id)
        for actor, scenario in [
            (self.admin.id, "website-flow"),
            (self.admin.id, "website-update-flow"),
            (self.freelancer.id, "website-preview-flow"),
        ]:
            with self.subTest(actor=actor, scenario=scenario):
                expected = Conflict if actor == self.admin.id else Forbidden
                with self.assertRaises(expected):
                    begin_mock_run(actor, "a" * 32, scenario=scenario)
                database.session.rollback()
        with self.assertRaises(BadRequest):
            begin_mock_run(self.admin.id, "b" * 32, scenario="unknown")
        database.session.rollback()
        self.assertEqual(database.session.query(MockRun).count(), 1)
        self.assertEqual(database.session.query(Job).filter_by(kind="MOCK_RUN").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MOCK_RUN_REQUESTED").count(), 1)

    def test_controlled_phase_transitions_commit_exact_short_plan_and_reject_proof_or_case_scope_replacement(self):
        for index, scenario in enumerate(["website-preview-flow", "website-update-flow"]):
            with self.subTest(scenario=scenario):
                parent = self.tick(self.begin([scenario], f"{index:032x}"))
                run = self.child(parent, scenario)
                job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
                cases = list(database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id)))
                with self.own_phase_lease(job):
                    for case in cases:
                        selected, original = case_step_plan(case.slug, scenario), case_step_plan(case.slug)
                        for stage in selected:
                            start_case_step(case.id)
                            before = deepcopy(case.report)
                            successor = original[original.index(stage) + 1]
                            for proof in [{"scenario": "website-flow"}, {"step_evidence": []}, {"step_evidence_version": 0}]:
                                with self.subTest(reserved_proof=list(proof)), self.assertRaises(ValueError):
                                    save_mock_step(case, successor, **proof)
                                database.session.rollback()
                                database.session.refresh(case)
                                self.assertEqual(case.report, before)
                            save_mock_step(case, successor)
                        self.assertEqual((case.stage, case.report["complete"]), ("COMPLETE", True))
                        self.assertEqual([step["id"] for step in case.report["step_evidence"]], selected)
                        self.assertTrue(all(step["status"] == "PASSED" for step in case.report["step_evidence"]))
                    self.assertEqual(database.session.query(Customer).count(), 0)
                    self.assertEqual(database.session.query(Job).filter(Job.kind.in_(["BUILD", "MAIL", "INVOICE", "PUBLISH"])).count(), 0)
                self.assertEqual(run.status, "RUNNING")
                run.active_slot, run.status = None, "FAILED"
                parent.status = "DONE"
                database.session.commit()

    def test_case_from_other_selected_scenario_is_rejected_before_owned_phase_changes(self):
        run = begin_mock_run(self.admin.id, "c" * 32, scenario="website-update-flow")
        case = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id))
        case.report = {**case.report, "scenario": "website-preview-flow"}
        database.session.commit()
        before = deepcopy(case.report)
        with self.assertRaises(ValueError):
            owned_run_site(case.id, locked=True)
        database.session.rollback()
        database.session.refresh(case)
        self.assertEqual(case.report, before)
        self.assertEqual(database.session.query(Customer).count(), 0)
