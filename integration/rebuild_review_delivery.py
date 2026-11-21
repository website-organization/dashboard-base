from unittest import TestCase
from unittest.mock import Mock, patch

from app.rebuild_plan_refinement import refine_rebuild_record
from app.rebuild_plan_storage import rebuild_record, validated_rebuild_record
from app.rebuild_review_delivery import incomplete_reading_subject
from integration.rebuild_plan_fixture import rebuild_proposal, rebuild_review


class ReviewDeliveryCases(TestCase):
    def setUp(self):
        self.context = {
            "page_index": 0,
            "source_sha256": "a" * 64,
            "missing_source_information": [],
            "groups": [{"kind": "TEXT", "items": [{"id": "one", "kind": "TEXT", "source": "Original"}]}],
            "capabilities": [],
        }
        self.plan = rebuild_proposal(self.context)
        self.finding = {
            "subject": incomplete_reading_subject,
            "reason": "Abschnitt 3 wurde gekürzt.",
            "next_action": "Abschnitt 3 vollständig lesen.",
        }
        self.incomplete = {**rebuild_review(), "uncertain": True, "coverage_complete": False, "findings": [self.finding]}
        self.record = rebuild_record(self.plan, self.context, self.incomplete)
        self.assertEqual(self.record["status"], "BLOCKED")

    def run_reviews(self, record, responses):
        state = {"pages": {}}
        prefix = "app.rebuild_plan_refinement."
        with (
            patch(prefix + "assess_rebuild_proposal", return_value=self.plan) as propose,
            patch(prefix + "assess_rebuild_review", side_effect=responses) as review,
            patch(prefix + "store_rebuild_record") as store,
        ):
            result = refine_rebuild_record(Mock(), self.context, record, state, "0", ())
        self.assertEqual(result, validated_rebuild_record(result, self.context))
        return result, propose, review, store

    def test_incomplete_reading_rechecks_same_plan_retains_failure_and_persists_before_review(self):
        ready, propose, review, store = self.run_reviews(self.record, [rebuild_review()])
        propose.assert_not_called()
        review.assert_called_once_with(self.context, self.plan, (), incomplete_reading=[self.finding])
        self.assertEqual([call.args[2]["status"] for call in store.call_args_list], ["PROPOSED", "READY"])
        self.assertEqual((ready["plan_sha256"], ready["previous_attempts"]), (self.record["plan_sha256"], [self.record]))

    def test_repeated_incomplete_reading_stays_blocked_and_resume_preserves_the_pending_review(self):
        pending = rebuild_record(self.plan, self.context, previous_attempts=[self.record])
        blocked, propose, review, _ = self.run_reviews(pending, [self.incomplete])
        propose.assert_not_called()
        self.assertEqual(review.call_count, 1)
        self.assertEqual(blocked["status"], "BLOCKED")

    def test_concrete_objection_after_incomplete_reading_gets_a_normal_proposal_revision(self):
        finding = {**self.finding, "subject": "Produktlink fehlt"}
        concrete = {**self.incomplete, "findings": [finding]}
        result, propose, review, _ = self.run_reviews(self.record, [concrete, rebuild_review()])
        self.assertEqual((propose.call_count, review.call_count, result["status"]), (1, 2, "READY"))
        self.assertEqual(result["previous_attempts"][0]["review"]["findings"], [finding])
