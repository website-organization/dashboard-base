from contextlib import ExitStack
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.rebuild_plan_validation import validate_completed_rebuild_plan
from app.source_initial_media import prepare_initial_media, prepare_original_inputs
from app.website_generation import generate_website
from integration import rebuild_planning


class OriginalPlanningBoundaryCases(rebuild_planning.RebuildPlanningCases):
    def test_original_planning_needs_no_generated_modules_and_keeps_the_site_unchanged(self):
        before = self.workspace.fingerprint()
        result = prepare_plans(self.progress, self.workspace)
        self.assertEqual(before, self.workspace.fingerprint())
        materials = result["materials"]
        self.assertEqual(materials["phase"], "ORIGINAL_PLANNING")
        for field in ("module_sources", "panoramas", "catalogs", "location_collections", "interactions"):
            self.assertEqual(materials[field], [])
        for call in self.proposals.call_args_list:
            self.assertEqual(call.args[0]["prepared_materials"]["phase"], "ORIGINAL_PLANNING")

    def test_later_implementation_bindings_do_not_change_the_original_plan_context(self):
        result = prepare_plans(self.progress, self.workspace)
        self.progress.save(
            "GENERATED",
            catalog_bindings=[{"source_page": 0, "page": "index.html"}],
            interaction_bindings=[{"source_page": 0, "kind": "NAVIGATION", "module": "later.ts"}],
            panorama_bindings=[{"source_page": 0, "module": "later-tour.ts"}],
        )
        contexts = validate_completed_rebuild_plan(self.progress.state, self.build.id)
        self.assertEqual(contexts.materials, result["materials"])

    def test_planning_rejects_an_accidental_website_write(self):
        from app.source_preservation import SourceFunctionUnavailable
        from integration.rebuild_plan_fixture import rebuild_proposal

        def modifying_proposal(context, images=()):
            (self.workspace.site / "premature.html").write_text("premature website")
            return rebuild_proposal(context, images)

        self.proposals.side_effect = modifying_proposal
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Website-Dateien"):
            prepare_plans(self.progress, self.workspace)
        self.assertEqual(self.progress.state["rebuild_plan"]["status"], "BLOCKED")


def prepare_plans(progress, workspace):
    from app.rebuild_plan_execution import prepare_rebuild_plans

    return prepare_rebuild_plans(progress, workspace, [])


class WebsitePreparationBoundaryCases(TestCase):
    def test_original_capture_does_not_prepare_website_files(self):
        progress = SimpleNamespace(state={"stage": "SOURCE_READY", "source": {"pages": []}}, build_id=1)
        reads = (
            "prepare_source_resources",
            "prepare_linked_booklets",
            "prepare_booklet_browser",
            "prepare_model_viewer_documents",
            "prepare_model_assets",
            "prepare_model_labels",
            "prepare_model_browser",
            "prepare_original_audit",
            "prepare_map_menu_browser",
            "prepare_original_catalogue",
            "check_source_functions",
        )
        writes = (
            "prepare_source_media",
            "prepare_source_downloads",
            "prepare_panorama_media",
            "prepare_panorama_quality",
            "prepare_panorama_bindings",
            "prepare_catalog_bindings",
            "prepare_map_bindings",
            "prepare_interaction_bindings",
            "prepare_generation_capacity",
        )
        with ExitStack() as stack:
            for name in reads:
                stack.enter_context(patch("app.source_initial_media." + name))
            for name in writes:
                stack.enter_context(patch("app.source_initial_media." + name, side_effect=AssertionError("Premature " + name)))
            stack.enter_context(patch("app.source_initial_media.transferred_source", return_value={}))
            prepare_original_inputs(progress, SimpleNamespace(root="/tmp"))

    def test_generation_preparation_runs_only_after_planning_and_its_gate(self):
        state = {"source": {"pages": []}, "base_names": [], "source_function_policy": 1}
        progress = SimpleNamespace(state=state, brief={"slug": "own-site"})
        workspace = SimpleNamespace(fingerprint=lambda: "original")
        repository = SimpleNamespace(site=SimpleNamespace(exists=lambda: False), root="/repository")
        order = []
        with ExitStack() as stack:
            scope = stack.enter_context(patch("app.website_generation.agent_workspace"))
            scope.return_value.__enter__.return_value = workspace
            stack.enter_context(patch("app.website_generation.inherit_form_backend"))
            stack.enter_context(patch("app.website_generation.shared_function_components", return_value=[]))
            stack.enter_context(patch("app.website_generation.prepare_original_inputs", side_effect=lambda *args: order.append("capture")))
            stack.enter_context(
                patch("app.website_generation.prepare_rebuild_plans", side_effect=lambda *args: order.append("plan") or {"materials": {}})
            )
            stack.enter_context(patch("app.website_generation.require_original_rebuild_plan", side_effect=lambda *args: order.append("gate")))
            stack.enter_context(patch("app.website_generation.prepare_initial_media", side_effect=RuntimeError("implementation reached")))
            with self.assertRaisesRegex(RuntimeError, "implementation reached"):
                generate_website(progress, repository, "/tmp")
        self.assertEqual(order, ["capture", "plan", "gate"])

    def test_implementation_materials_remain_in_the_implementation_step(self):
        progress = SimpleNamespace(state={"source": {"pages": []}})
        expected = (
            "prepare_original_catalogue",
            "prepare_source_media",
            "prepare_source_downloads",
            "prepare_panorama_media",
            "prepare_panorama_quality",
            "prepare_panorama_bindings",
            "prepare_catalog_bindings",
            "prepare_map_bindings",
            "prepare_interaction_bindings",
            "prepare_generation_capacity",
        )
        order = []
        with ExitStack() as stack:
            for name in expected:
                stack.enter_context(patch("app.source_initial_media." + name, side_effect=lambda *args, name=name: order.append(name)))
            stack.enter_context(patch("app.source_initial_media.apply_original_projection", return_value={}))
            stack.enter_context(patch("app.source_initial_media.native_original_projection", return_value={}))
            prepare_initial_media(progress, SimpleNamespace(), None)
        self.assertEqual(order, list(expected))
