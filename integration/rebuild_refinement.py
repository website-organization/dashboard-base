from copy import deepcopy
from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.models import WebsiteRebuildPlan
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.rebuild_plan_storage import load_rebuild_record, store_rebuild_record
from app.rebuild_plan_validation import validate_completed_rebuild_plan
from app.source_preservation import SourceFunctionUnavailable
from integration.rebuild_dependency_fixture import dependency_fixture, dependency_proposal
from integration.rebuild_plan_fixture import rebuild_review
from integration.support import IntegrationCase


class RebuildRefinementCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.build, self.progress, self.contexts = dependency_fixture(self, [[]])
        self.proposer = self.start_patch("app.rebuild_plan_execution.assess_rebuild_proposal", self.initial_proposal)
        self.reviewer = self.start_patch("app.rebuild_plan_execution.assess_rebuild_review", self.initial_review)
        self.refiner = self.start_patch("app.rebuild_plan_refinement.assess_rebuild_proposal", self.refined_proposal)
        self.verifier = self.start_patch("app.rebuild_plan_refinement.assess_rebuild_review", lambda *args: rebuild_review())

    def start_patch(self, target, implementation):
        mocked = patch(target, side_effect=implementation)
        result = mocked.start()
        self.addCleanup(mocked.stop)
        return result

    def initial_proposal(self, context, images):
        plan = dependency_proposal(context, images)
        if context["page_index"] == 0:
            plan["blockers"] = [{"subject": "keyboard", "reason": "Unbelegter Verlust", "next_action": "Zustandsfolge gegen Code prüfen"}]
        return plan

    def initial_review(self, context, plan, images):
        return (
            {
                **rebuild_review(),
                "findings": [{"subject": "keyboard", "reason": "Vorschlag widerspricht dem Code", "next_action": "Vorschlag berichtigen"}],
            }
            if context["page_index"] == 0
            else rebuild_review()
        )

    def refined_proposal(self, context, images, previous_attempt):
        self.assertEqual(previous_attempt["status"], "BLOCKED")
        self.assertTrue(previous_attempt["review"]["findings"])
        return dependency_proposal(context, images)

    def test_contradictory_proposal_is_revised_once_independently_checked_and_preserves_full_history_after_restart(self):
        result = prepare_rebuild_plans(self.progress, None, [])
        self.assertEqual(result["status"], "APPROVED")
        row = database.session.query(WebsiteRebuildPlan).filter_by(page_index=0).one()
        self.assertEqual(len(row.record["previous_attempts"]), 1)
        prior = row.record["previous_attempts"][0]
        self.assertEqual((prior["status"], row.record["status"]), ("BLOCKED", "READY"))
        self.assertEqual(prior["review"], self.initial_review({"page_index": 0}, None, None))
        validate_completed_rebuild_plan(self.progress.state, self.build.id)
        restarted = BuildProgress({"build_id": self.build.id})
        self.assertEqual(prepare_rebuild_plans(restarted, None, []), result)
        self.assertEqual((self.refiner.call_count, self.verifier.call_count), (1, 1))

    def test_revised_blocker_remains_blocked_without_repeated_model_calls(self):
        self.refiner.side_effect = lambda context, images, previous_attempt: self.initial_proposal(context, images)
        for _ in range(2):
            with self.assertRaises(SourceFunctionUnavailable):
                prepare_rebuild_plans(self.progress, None, [])
        self.assertEqual((self.refiner.call_count, self.verifier.call_count), (1, 1))
        self.assertEqual(self.progress.state["rebuild_plan"]["status"], "BLOCKED")

    def test_interrupted_refinement_review_reuses_persisted_revised_proposal(self):
        self.verifier.side_effect = RuntimeError("review interrupted")
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            prepare_rebuild_plans(self.progress, None, [])
        row = database.session.query(WebsiteRebuildPlan).filter_by(page_index=0).one()
        self.assertEqual((row.record["status"], len(row.record["previous_attempts"])), ("PROPOSED", 1))
        self.reviewer.side_effect = lambda *args: rebuild_review()
        restarted = BuildProgress({"build_id": self.build.id})
        self.assertEqual(prepare_rebuild_plans(restarted, None, [])["status"], "APPROVED")
        self.assertEqual(self.refiner.call_count, 1)

    def test_changed_or_removed_history_cannot_replace_saved_review(self):
        prepare_rebuild_plans(self.progress, None, [])
        context = self.contexts.page(0)
        row = database.session.query(WebsiteRebuildPlan).filter_by(page_index=0).one()
        original = deepcopy(row.record)
        for change in ["remove", "modify"]:
            candidate = deepcopy(original)
            if change == "remove":
                candidate.pop("previous_attempts")
            else:
                candidate["previous_attempts"][0]["review"]["uncertain"] = True
            with self.assertRaises(ValueError):
                store_rebuild_record(self.progress, context, candidate)
            database.session.rollback()
        self.assertEqual(load_rebuild_record(self.build.id, context), original)

    def test_negative_independent_review_is_revised_once_without_discarding_its_findings(self):
        negative = {**self.initial_review({"page_index": 0}, None, None), "functions_feasible": False, "uncertain": True}
        self.reviewer.side_effect = lambda context, *args: negative if context["page_index"] == 0 else rebuild_review()
        self.assertEqual(prepare_rebuild_plans(self.progress, None, [])["status"], "APPROVED")
        row = database.session.query(WebsiteRebuildPlan).filter_by(page_index=0).one()
        self.assertEqual(row.record["previous_attempts"][0]["review"], negative)
        self.assertEqual(row.record["review"], rebuild_review())
        restarted = BuildProgress({"build_id": self.build.id})
        self.assertEqual(prepare_rebuild_plans(restarted, None, [])["status"], "APPROVED")
        self.assertEqual((self.refiner.call_count, self.verifier.call_count), (1, 1))

    def test_negative_revised_review_stays_blocked_and_cannot_start_another_refinement(self):
        negative = {**self.initial_review({"page_index": 0}, None, None), "media_sharpness_evidenced": False, "uncertain": True}
        self.reviewer.side_effect = lambda context, *args: negative if context["page_index"] == 0 else rebuild_review()
        self.verifier.side_effect = lambda *args: negative
        for _ in range(2):
            with self.assertRaises(SourceFunctionUnavailable):
                prepare_rebuild_plans(self.progress, None, [])
        row = database.session.query(WebsiteRebuildPlan).filter_by(page_index=0).one()
        self.assertEqual((row.record["status"], row.record["review"]), ("BLOCKED", negative))
        self.assertEqual(row.record["previous_attempts"][0]["review"], negative)
        self.assertEqual((self.refiner.call_count, self.verifier.call_count), (1, 1))
