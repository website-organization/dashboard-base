from threading import Barrier
from unittest.mock import patch

from app.build_progress import BuildProgress
from app.rebuild_dependency_bindings import validate_embedded_record_references
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.rebuild_plan_validation import validate_completed_rebuild_plan
from integration.rebuild_dependency_fixture import dependency_fixture, dependency_proposal, dependency_review
from integration.support import IntegrationCase


class ParallelRebuildCases(IntegrationCase):
    def test_independent_proposals_overlap_and_restored_parents_use_only_verified_children(self):
        with self.application.app_context():
            self.application.config["REBUILD_PLAN_WORKERS"] = 2
            build, progress, _ = dependency_fixture(self, [[1, 2], [], []])
            meeting = Barrier(2, timeout=5)

            def concurrent_proposal(context, images, **options):
                self.assertIn(context["page_index"], {1, 2})
                self.assertFalse(context["verified_dependency_plans"])
                self.assertIsNotNone(options["evidence"])
                meeting.wait()
                return dependency_proposal(context, images)

            with (
                patch("app.rebuild_parallel_proposals.assess_rebuild_proposal", side_effect=concurrent_proposal) as concurrent,
                patch("app.rebuild_plan_execution.assess_rebuild_proposal", side_effect=dependency_proposal) as sequential,
                patch("app.rebuild_plan_execution.assess_rebuild_review", side_effect=dependency_review) as reviews,
            ):
                state = prepare_rebuild_plans(progress, None, [])
                self.assertEqual(state["status"], "APPROVED")
                parent, global_plan = [call.args[0] for call in sequential.call_args_list]
                self.assertEqual([entry["page_index"] for entry in parent["verified_dependency_plans"]], [1, 2])
                self.assertEqual([entry["page_index"] for entry in global_plan["verified_dependency_plans"]], [0, 1, 2])
                self.assertEqual([call.args[0]["page_index"] for call in reviews.call_args_list], [1, 2, 0, None])
                validate_completed_rebuild_plan(progress.state, build.id)
                resumed = BuildProgress({"build_id": build.id})
                self.assertEqual(prepare_rebuild_plans(resumed, None, []), state)
                self.assertEqual((concurrent.call_count, sequential.call_count, reviews.call_count), (2, 2, 4))

    def test_embedded_capability_cannot_claim_the_checked_hash_of_another_child(self):
        first, second = "a" * 64, "b" * 64
        context = {
            "verified_dependency_plans": [{"path": "pages/one.html", "record_sha256": first}, {"path": "pages/two.html", "record_sha256": second}],
            "capabilities": [{"id": "frame", "source": {"embedded_path": "pages/one.html"}}],
        }
        capability = {"id": "frame", "reason": "Benötigt geprüfte Einbettung", "acceptance": ["Erreichbar ist pages/one.html."]}
        for reference in ["pages/one.html", f"verified_plan_record_sha256 = `{first}`"]:
            validate_embedded_record_references({"capabilities": [{**capability, "implementation": reference}]}, context)
        with self.assertRaisesRegex(ValueError, "pages/one.html.*falsche Datensatzprüfsumme"):
            validate_embedded_record_references({"capabilities": [{**capability, "implementation": f"record_sha256 `{second}`"}]}, context)
