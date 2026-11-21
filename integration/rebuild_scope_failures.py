from unittest.mock import patch

from app.build_progress import BuildProgress
from app.job_build_progress import step_counts
from app.rebuild_plan_errors import InvalidRebuildAssessment
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.rebuild_plan_validation import validate_completed_rebuild_plan
from app.source_preservation import SourceFunctionUnavailable
from integration.rebuild_dependency_fixture import dependency_fixture, dependency_proposal, dependency_review
from integration.support import IntegrationCase


class RebuildScopeFailureCases(IntegrationCase):
    def test_independent_pages_finish_and_restart_recovers_only_failed_scopes_and_their_dependents(self):
        self.enterContext(self.application.app_context())
        build, progress, _ = dependency_fixture(self, [[1], [], [], []])

        def propose(context, images):
            if context["page_index"] == 1:
                raise InvalidRebuildAssessment(ValueError("Pflichtdokument unvollständig"), context, None, "PROPOSAL")
            return dependency_proposal(context, images)

        def review(context, plan, images):
            if context["page_index"] == 2:
                raise InvalidRebuildAssessment(ValueError("Begründung unvollständig"), context, {}, "REVIEW")
            return dependency_review(context, plan, images)

        propose = self.enterContext(patch("app.rebuild_plan_execution.assess_rebuild_proposal", side_effect=propose))
        review = self.enterContext(patch("app.rebuild_plan_execution.assess_rebuild_review", side_effect=review))
        with self.assertRaises(SourceFunctionUnavailable):
            prepare_rebuild_plans(progress, None, [])
        state = progress.state["rebuild_plan"]
        self.assertEqual(set(state["failed_attempts"]), {"1", "2"})
        self.assertEqual(state["pages"]["3"]["status"], "READY")
        waiting = [{"page_index": 0, "waiting_for_pages": [1]}, {"page_index": None, "waiting_for_pages": [0, 1, 2]}]
        self.assertEqual(state["pending_dependencies"], waiting)
        self.assertEqual(state["blocked_scopes"], 4)
        self.assertIn("2 ungeklärt", step_counts(progress.state)["rebuild_plan"][2])
        self.assertIn("Pflichtdokument unvollständig", progress.state["source_review"])
        with self.assertRaises(ValueError):
            validate_completed_rebuild_plan(progress.state, build.id)
        for mock, effect in [(propose, dependency_proposal), (review, dependency_review)]:
            mock.reset_mock()
            mock.side_effect = effect
        restarted = BuildProgress({"build_id": build.id})
        result = prepare_rebuild_plans(restarted, None, [])
        self.assertEqual(result["status"], "APPROVED")
        self.assertNotIn("failed_attempts", result)
        self.assertEqual([call.args[0]["page_index"] for call in propose.call_args_list], [1, 0, None])
        self.assertEqual([call.args[0]["page_index"] for call in review.call_args_list], [1, 0, 2, None])
        validate_completed_rebuild_plan(restarted.state, build.id)
