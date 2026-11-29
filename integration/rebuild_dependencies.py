from unittest.mock import patch

from app.agent_generation import requested_changes
from app.build_artifact_records import persist_artifact_record, required_artifact
from app.database import database
from app.models import WebsiteBuild
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.rebuild_plan_order import rebuild_scope_order
from app.rebuild_plan_validation import validate_completed_rebuild_plan
from app.source_preservation import SourceFunctionUnavailable
from integration.rebuild_dependency_fixture import dependency_fixture, dependency_proposal
from integration.support import IntegrationCase


class RebuildDependencyCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.proposals = self.enterContext(patch("app.rebuild_plan_execution.assess_rebuild_proposal", side_effect=dependency_proposal))

    def test_foreign_build_child_row_cannot_satisfy_own_embedded_plan(self):
        build, progress, _ = dependency_fixture(self, [[1], []])
        prepare_rebuild_plans(progress, None, [])
        row = required_artifact("plans", build.id, page_index=1)
        foreign = WebsiteBuild(customer_id=build.customer_id)
        database.session.add(foreign)
        database.session.flush()
        row.build_id = foreign.id
        persist_artifact_record(row)
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "fehlt"):
            validate_completed_rebuild_plan(progress.state, build.id)

    def test_cyclic_embeddings_keep_independent_scopes_executable(self):
        _, progress, contexts = dependency_fixture(self, [[1], [0], []])
        self.assertEqual(rebuild_scope_order(contexts), [1, 0, 2, None])
        with self.assertRaises(SourceFunctionUnavailable):
            prepare_rebuild_plans(progress, None, [])
        self.assertEqual(set(progress.state["rebuild_plan"]["pages"]), {"2"})
        self.assertEqual([call.args[0]["page_index"] for call in self.proposals.call_args_list], [2])

    def test_navigation_cycles_do_not_create_embedded_dependencies(self):
        _, progress, contexts = dependency_fixture(self, [[], []])
        self.assertEqual(rebuild_scope_order(contexts), [0, 1, None])
        self.assertEqual(prepare_rebuild_plans(progress, None, [])["status"], "PLANNED")
        self.assertTrue(all(not call.args[0]["verified_dependency_plans"] for call in self.proposals.call_args_list[:2]))

    def test_creation_and_repair_receive_the_approved_global_plan_and_reject_modified_storage(self):
        _, progress, contexts = dependency_fixture(self, [[], []])
        prepare_rebuild_plans(progress, None, [])
        brief = {"original_website": contexts.source, "page_routes": contexts.routes}
        with patch("app.agent_generation.generate_changes") as model:
            row = required_artifact("plans", progress.build_id, page_index=-1)
            for feedback in (None, {"issues": []}):
                requested_changes(progress, None, brief, feedback)
                self.assertEqual(model.call_args.args[1]["website_rebuild_plan"]["plan"], row.record["plan"])
            row.record = {**row.record, "status": "BLOCKED"}
            persist_artifact_record(row)
            database.session.commit()
            with self.assertRaisesRegex(ValueError, "verändert"):
                requested_changes(progress, None, brief, None)
            self.assertEqual(model.call_count, 2)

    def test_self_embedding_stops_before_any_model_call(self):
        _, progress, _ = dependency_fixture(self, [[0], []])
        with self.assertRaisesRegex(SourceFunctionUnavailable, "selbst"):
            prepare_rebuild_plans(progress, None, [])
        self.assertFalse(self.proposals.called)
