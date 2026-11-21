from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.generation_capacity import generation_capacity, prepare_generation_capacity
from app.generation_scope import generation_paths
from app.source_preservation import SourceFunctionUnavailable
from integration import generation_long_page_scope


class GenerationCapacityCases(TestCase):
    def fixture(self):
        state = generation_long_page_scope.GenerationLongPageScopeCases().fixture()
        state["stage"] = "REBUILD_PLANNING"
        return state

    def test_complete_sections_and_existing_media_are_counted_once_before_generation(self):
        state = self.fixture()
        paths = generation_paths(state, 0, len(state["source"]["pages"]))
        self.assertGreater(len(paths), len(state["source"]["pages"]))
        inventory = {paths[0]: 5, "media/own.png": 10}
        with patch("app.generation_capacity.maximum_website_files", len(paths) + 1):
            capacity = generation_capacity(state, inventory)
        self.assertEqual(capacity["status"], "MINIMUM_FITS")
        self.assertEqual(capacity["required_html_files"], len(paths))
        self.assertEqual(capacity["minimum_required_files"], len(paths) + 1)
        self.assertEqual(capacity["remaining_files"], 0)
        self.assertFalse(capacity["additional_generated_files_included"])
        self.assertEqual(inventory, {paths[0]: 5, "media/own.png": 10})

    def test_exceeded_capacity_remains_visible_as_source_review_without_changing_website_files(self):
        state = self.fixture()
        progress = SimpleNamespace(state=state, save=lambda stage, **values: state.update(stage=stage, **values))
        inventory = {"media/own.png": 20}
        workspace = SimpleNamespace(inventory=lambda: inventory.copy())
        with patch("app.generation_capacity.maximum_website_files", 1), self.assertRaisesRegex(SourceFunctionUnavailable, "mindestens"):
            prepare_generation_capacity(progress, workspace)
        self.assertEqual(state["stage"], "SOURCE_REVIEW")
        self.assertEqual(state["source_review_step"], "website_capacity")
        self.assertEqual(state["generation_capacity"]["status"], "EXCEEDED")
        self.assertIn("CSS-/TypeScript", state["source_review"])
        self.assertEqual(inventory, {"media/own.png": 20})

    def test_fitting_capacity_preserves_the_current_stage_and_rechecks_after_source_changes(self):
        state = self.fixture()
        saved = []

        def save(stage, **values):
            saved.append(stage)
            state.update(stage=stage, **values)

        progress = SimpleNamespace(state=state, save=save)
        workspace = SimpleNamespace(inventory=lambda: {"media/own.png": 20})
        first = prepare_generation_capacity(progress, workspace)
        self.assertEqual(saved, ["REBUILD_PLANNING"])
        self.assertEqual(prepare_generation_capacity(progress, workspace), first)
        self.assertEqual(len(saved), 1)
        state["source"]["pages"].pop()
        changed = prepare_generation_capacity(progress, workspace)
        self.assertNotEqual(changed["source_sha256"], first["source_sha256"])
        self.assertEqual(changed["minimum_required_files"], first["minimum_required_files"] - 1)
