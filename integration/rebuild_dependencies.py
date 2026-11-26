from copy import deepcopy
from unittest.mock import patch

from app.agent_generation import requested_changes
from app.build_progress import BuildProgress
from app.database import database
from app.models import WebsiteBuild, WebsiteRebuildPlan
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.rebuild_plan_order import rebuild_scope_order
from app.rebuild_plan_validation import validate_completed_rebuild_plan
from app.rebuild_prompt import compact_rebuild_context
from app.rebuild_scope_policy import rebuild_scope_instructions
from app.source_function_inventory import inventory_digest
from app.source_preservation import SourceFunctionUnavailable
from integration.rebuild_dependency_fixture import dependency_fixture, dependency_proposal, dependency_review
from integration.rebuild_plan_fixture import rebuild_review
from integration.support import IntegrationCase


class RebuildDependencyCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.proposals = self.enterContext(patch("app.rebuild_plan_execution.assess_rebuild_proposal", side_effect=dependency_proposal))
        self.reviews = self.enterContext(patch("app.rebuild_plan_execution.assess_rebuild_review", side_effect=dependency_review))

    def test_nested_embeddings_are_reviewed_before_parents_and_global_with_exact_persistent_child_decisions(self):
        build, progress, contexts = dependency_fixture(self, [[1], [2], []])
        self.assertEqual(rebuild_scope_order(contexts), [2, 1, 0, None])
        state = prepare_rebuild_plans(progress, None, [])
        inputs = [call.args[0] for call in self.proposals.call_args_list]
        self.assertEqual([value["page_index"] for value in inputs], [2, 1, 0, None])
        for context, child in [(inputs[1], 2), (inputs[2], 1)]:
            receipt = context["verified_dependency_plans"][0]
            row = database.session.query(WebsiteRebuildPlan).filter_by(build_id=build.id, page_index=child).one()
            self.assertEqual((receipt["build_id"], receipt["record_sha256"], receipt["plan"]), (build.id, row.record_sha256, row.record["plan"]))
            self.assertEqual(receipt["review"], row.record["review"])
            embedded = compact_rebuild_context(context)["embedded_original_evidence"][0]
            self.assertEqual(embedded["verified_plan_record_sha256"], row.record_sha256)
            self.assertNotIn("groups", embedded)
        self.assertEqual([entry["page_index"] for entry in inputs[3]["verified_dependency_plans"]], [0, 1, 2])
        self.assertEqual((state["status"], state["blocked_scopes"], state["pending_dependencies"]), ("APPROVED", 0, []))
        validated = validate_completed_rebuild_plan(progress.state, build.id)
        self.assertEqual(validated.page(0), inputs[2])
        restarted = BuildProgress({"build_id": build.id})
        self.assertEqual(prepare_rebuild_plans(restarted, None, []), state)
        self.assertEqual((self.proposals.call_count, self.reviews.call_count), (4, 4))

    @patch("app.rebuild_plan_refinement.assess_rebuild_proposal", side_effect=lambda context, images, previous_attempt: dependency_proposal(context))
    @patch("app.rebuild_plan_refinement.assess_rebuild_review", return_value={**rebuild_review(), "uncertain": True})
    def test_uncertain_child_suspends_parent_and_global_without_wasting_their_model_calls(self, verifier, refiner):
        _, progress, _ = dependency_fixture(self, [[1], []])
        self.reviews.side_effect = lambda context, plan, images: {**rebuild_review(), "uncertain": True}
        with self.assertRaises(SourceFunctionUnavailable):
            prepare_rebuild_plans(progress, None, [])
        state = BuildProgress({"build_id": progress.build_id}).state["rebuild_plan"]
        self.assertEqual(state["blocked_scopes"], 3)
        self.assertEqual(set(state["pages"]), {"1"})
        self.assertEqual(
            state["pending_dependencies"], [{"page_index": 0, "waiting_for_pages": [1]}, {"page_index": None, "waiting_for_pages": [0, 1]}]
        )
        with self.assertRaises(SourceFunctionUnavailable):
            prepare_rebuild_plans(progress, None, [])
        self.assertEqual((self.proposals.call_count, self.reviews.call_count), (1, 1))
        self.assertEqual((refiner.call_count, verifier.call_count), (1, 1))

    def test_changed_child_sql_decision_is_rejected_before_parent_or_global_can_reuse_approval(self):
        build, progress, _ = dependency_fixture(self, [[1], []])
        prepare_rebuild_plans(progress, None, [])
        row = database.session.query(WebsiteRebuildPlan).filter_by(build_id=build.id, page_index=1).one()
        record = deepcopy(row.record)
        record["plan"]["overview"] = "Changed child plan"
        row.record, row.record_sha256 = record, inventory_digest(record)
        database.session.commit()
        with self.assertRaises(ValueError):
            validate_completed_rebuild_plan(progress.state, build.id)
        with self.assertRaises(SourceFunctionUnavailable):
            prepare_rebuild_plans(progress, None, [])
        self.assertEqual((self.proposals.call_count, self.reviews.call_count), (3, 3))

    def test_foreign_build_child_row_cannot_satisfy_own_embedded_plan(self):
        build, progress, _ = dependency_fixture(self, [[1], []])
        prepare_rebuild_plans(progress, None, [])
        row = database.session.query(WebsiteRebuildPlan).filter_by(build_id=build.id, page_index=1).one()
        foreign = WebsiteBuild(customer_id=build.customer_id)
        database.session.add(foreign)
        database.session.flush()
        row.build_id = foreign.id
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "fehlt"):
            validate_completed_rebuild_plan(progress.state, build.id)

    def test_cyclic_embeddings_stop_before_any_model_call(self):
        _, progress, contexts = dependency_fixture(self, [[1], [0]])
        with self.assertRaisesRegex(ValueError, "Zyklische"):
            rebuild_scope_order(contexts)
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Zyklische"):
            prepare_rebuild_plans(progress, None, [])
        self.assertFalse(self.proposals.called)

    def test_navigation_cycles_do_not_create_embedded_dependencies(self):
        _, progress, contexts = dependency_fixture(self, [[], []])
        self.assertEqual(rebuild_scope_order(contexts), [0, 1, None])
        self.assertEqual(prepare_rebuild_plans(progress, None, [])["status"], "APPROVED")
        self.assertTrue(all(not call.args[0]["verified_dependency_plans"] for call in self.proposals.call_args_list[:2]))

    def test_creation_and_repair_receive_the_approved_global_plan_and_reject_modified_storage(self):
        _, progress, contexts = dependency_fixture(self, [[], []])
        prepare_rebuild_plans(progress, None, [])
        brief = {"original_website": contexts.source, "page_routes": contexts.routes}
        with patch("app.agent_generation.generate_changes") as model:
            row = database.session.query(WebsiteRebuildPlan).filter_by(build_id=progress.build_id, page_index=-1).one()
            for feedback in (None, {"issues": []}):
                requested_changes(progress, None, brief, feedback)
                self.assertEqual(model.call_args.args[1]["website_rebuild_plan"]["plan"], row.record["plan"])
            row.record = {**row.record, "status": "BLOCKED"}
            database.session.commit()
            with self.assertRaisesRegex(ValueError, "verändert"):
                requested_changes(progress, None, brief, None)
            self.assertEqual(model.call_count, 2)

    def test_changed_page_policy_resumes_only_its_own_plan_and_verified_dependents(self):
        build, progress, _ = dependency_fixture(self, [[1], [], []])
        first = prepare_rebuild_plans(progress, None, [])
        self.reviews.reset_mock()
        self.proposals.reset_mock()

        def scoped_policy(context):
            return rebuild_scope_instructions(context) + (" Neue Bildsprache" if context["page_index"] == 1 else "")

        with patch("app.rebuild_plan_context.rebuild_scope_instructions", side_effect=scoped_policy):
            second = prepare_rebuild_plans(BuildProgress({"build_id": build.id}), None, [])
            self.assertEqual(second["status"], "APPROVED")
            self.assertEqual([call.args[0]["page_index"] for call in self.reviews.call_args_list], [1, 0, None])
            self.assertEqual(first["pages"]["2"], second["pages"]["2"])
            self.assertNotEqual(first["pages"]["1"], second["pages"]["1"])
            self.proposals.assert_not_called()
            restarted = BuildProgress({"build_id": build.id})
            validate_completed_rebuild_plan(restarted.state, build.id)
            self.assertEqual(prepare_rebuild_plans(restarted, None, []), second)
            self.assertEqual(self.reviews.call_count, 3)

    def test_self_embedding_stops_before_any_model_call(self):
        _, progress, _ = dependency_fixture(self, [[0], []])
        with self.assertRaisesRegex(SourceFunctionUnavailable, "selbst"):
            prepare_rebuild_plans(progress, None, [])
        self.assertFalse(self.proposals.called)
