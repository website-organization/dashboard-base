import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app.source_function_plan import prepare_source_function_plans
from app.test_cases.source_function_plan import planned_page, planning_fixture


class FunctionBuiltPlanCases(TestCase):
    def test_built_html_and_release_changes_replan_affected_pages_even_with_identical_sources(self):
        files, workspace, progress = planning_fixture()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = {"root": root, "identity": {"commit": "a" * 40}, "files": {}}
            for name in ("index.html", "pages/page-2.html"):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(files[name])
                artifact["files"][name] = hashlib.sha256(files[name]).hexdigest()
            with patch("app.source_function_plan.page_function_plan", side_effect=planned_page) as model:
                prepare_source_function_plans(progress, workspace, artifact=artifact)
                self.assertEqual(model.call_count, 2)
                model.reset_mock()
                prepare_source_function_plans(progress, workspace, artifact=artifact)
                model.assert_not_called()
                (root / "index.html").write_bytes(b"changed compiled HTML without changing source")
                with self.assertRaisesRegex(ValueError, "tatsächlich gebauten"):
                    prepare_source_function_plans(progress, workspace, artifact=artifact)
                model.assert_not_called()
                artifact["files"]["index.html"] = hashlib.sha256((root / "index.html").read_bytes()).hexdigest()
                prepare_source_function_plans(progress, workspace, artifact=artifact)
                self.assertEqual(model.call_count, 1)
                model.reset_mock()
                artifact["identity"]["commit"] = "b" * 40
                prepare_source_function_plans(progress, workspace, artifact=artifact)
                self.assertEqual(model.call_count, 2)
                self.assertEqual(workspace.files(), files)
