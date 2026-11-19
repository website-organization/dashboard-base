from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.agent_workspace import AgentWorkspace
from app.source_function_components import shared_function_components
from app.source_function_inventory import inventory_digest
from app.source_function_plan import prepare_source_function_plans
from app.source_function_release import ensure_function_release_plan
from app.test_cases.source_fixtures import source_page


class SourceFunctionReleaseCases(TestCase):
    def test_changed_shared_release_code_replans_its_actual_files_while_identical_components_need_no_copy_or_model(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            workspace = AgentWorkspace(root, "own-release-site")
            original = "<p>Eigene Information</p>"
            workspace.apply({"files": [{"path": "index.html", "content": original}], "delete": []})
            shared = root / "shared"
            shared.mkdir()
            component = shared / "own.ts"
            component.write_text("export const own = 1;")
            state = {"source": {"pages": [source_page(original)]}, "source_function_policy": 1}
            progress = SimpleNamespace(state=state, brief={}, verify=lambda: None)
            progress.save = lambda stage, **values: progress.state.update(stage=stage, **values)
            repository = SimpleNamespace(root=root, slug=workspace.slug, site=workspace.site)
            first = prepare_source_function_plans(progress, workspace, shared_function_components(root))
            with patch("app.source_function_release.agent_workspace") as copied:
                ensure_function_release_plan(progress, repository)
                copied.assert_not_called()
            component.write_text("export const own = 2;")
            with patch("app.source_function_plan.assess_source_functions") as model:
                ensure_function_release_plan(progress, repository)
                model.assert_not_called()
            second = progress.state["function_planning"]
            self.assertNotEqual(first["website_sha256"], second["website_sha256"])
            self.assertNotEqual(first["components_sha256"], second["components_sha256"])
            self.assertEqual(second["components_sha256"], inventory_digest(shared_function_components(root)))
            self.assertTrue(second["complete"])
            with patch("app.source_function_release.agent_workspace") as copied:
                ensure_function_release_plan(progress, repository)
                copied.assert_not_called()
            component.write_text("export const own = 3;")
            with (
                patch("app.source_function_release.prepare_source_function_plans", side_effect=ValueError("Ungültige Funktion")),
                self.assertRaisesRegex(ValueError, "Ungültige Funktion"),
            ):
                ensure_function_release_plan(progress, repository)
            self.assertEqual(progress.state["function_planning"], second)
            self.assertEqual((workspace.site / "index.html").read_text(), original)
