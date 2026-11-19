import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.agent_workspace import AgentWorkspace
from app.source_function_components import function_component_brief, function_website_identity, shared_function_components
from app.source_function_plan import prepare_source_function_plans
from app.test_cases.function_case_protocol import function_case
from app.test_cases.source_fixtures import source_page


class SourceFunctionComponentCases(TestCase):
    def test_planning_reads_the_actual_referenced_engine_and_styles_and_rejects_missing_or_escaping_entries(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            (root / "shared").mkdir()
            (root / "shared/own.ts").write_text('import "own-viewer"; import "own-viewer/style.css";')
            package = root / "node_modules/own-viewer"
            package.mkdir(parents=True)
            manifest = package / "package.json"
            manifest.write_text(json.dumps({"name": "own-viewer", "main": "engine.js", "version": "1"}))
            engine = package / "engine.js"
            engine.write_text("void 0;" * 3000 + 'element.className = "actual-own-context-menu";')
            (package / "style.css").write_text(".actual-own-context-menu { display: block; }")
            values = shared_function_components(root)
            self.assertEqual(len(values), 4)
            self.assertTrue(any("actual-own-context-menu" in entry["content"] for entry in values))
            brief = function_component_brief(values)
            selected = next(entry for entry in brief if entry["path"].endswith("engine.js"))
            self.assertTrue(selected["partial"])
            self.assertLess(sum(len(entry["content"]) for entry in selected["excerpts"]), len(engine.read_text()))
            self.assertTrue(any("actual-own-context-menu" in entry["content"] for entry in selected["excerpts"]))
            complete = next(entry for entry in function_component_brief(values, complete_library_limit=65536) if entry["path"].endswith("engine.js"))
            self.assertEqual(complete["content"], engine.read_text())
            self.assertNotIn("partial", complete)
            self.assertEqual(next(entry["content"] for entry in values if entry["path"].endswith("engine.js")), engine.read_text())
            identity = function_website_identity("a" * 64, values)
            engine.write_text('const control = "changed-own-context-menu";')
            self.assertNotEqual(function_website_identity("a" * 64, shared_function_components(root)), identity)
            outside = root / "private.js"
            outside.write_text("own private unrelated data")
            for main in ["../../private.js", str(outside), "missing.js"]:
                manifest.write_text(json.dumps({"name": "own-viewer", "main": main}))
                with self.subTest(main=main), self.assertRaises(ValueError):
                    shared_function_components(root)
            manifest.write_text(json.dumps({"name": "own-viewer", "main": "engine.js"}))
            engine.unlink()
            engine.symlink_to(outside)
            with self.assertRaises(ValueError):
                shared_function_components(root)
            self.assertEqual(outside.read_text(), "own private unrelated data")

    def test_dependency_change_replans_previously_completed_function_cases_while_identical_dependencies_resume_without_model_calls(self):
        with TemporaryDirectory() as location:
            workspace = AgentWorkspace(location, "own-component-site")
            content = '<button id="calculate">Berechnen</button><output id="total">0</output>'
            workspace.apply({"files": [{"path": "index.html", "content": content}], "delete": []})
            source = source_page(content)
            source["media"] = [{"url": "https://own-source.example.invalid/card.png"}]
            progress = SimpleNamespace(state={"source": {"pages": [source]}}, verify=lambda: None)
            progress.save = lambda stage, **values: progress.state.update(stage=stage, **values)
            components = [{"path": "shared/own.ts", "content": "export const own = 1;"}]
            answer = {
                "capabilities": [{"id": "p0:control0", "status": "CASES_REQUIRED", "reason": "Originalberechnung", "case_ids": ["calculate"]}],
                "cases": [function_case()],
            }
            with patch("app.source_function_plan.assess_source_functions", return_value=answer) as model:
                first = prepare_source_function_plans(progress, workspace, components)
                model.assert_called_once()
            with patch("app.source_function_plan.assess_source_functions") as model:
                self.assertEqual(prepare_source_function_plans(progress, workspace, components), first)
                model.assert_not_called()
            components[0]["content"] = "export const own = 2;"
            with patch("app.source_function_plan.assess_source_functions", return_value=answer) as model:
                second = prepare_source_function_plans(progress, workspace, components)
                model.assert_called_once()
            self.assertNotEqual(first["website_sha256"], second["website_sha256"])
            self.assertTrue(second["complete"])
            information = {"source_sha256": "c" * 64, "kind": "TEXT_GRAPHIC", "texts": ["Kontakt 0123"], "uncertain": False}
            progress.state["media_library"] = [{"url": "https://own-source.example.invalid/card.png", "source_information": information}]
            with patch("app.source_function_plan.assess_source_functions", return_value=answer) as model:
                third = prepare_source_function_plans(progress, workspace, components)
            self.assertEqual(model.call_args.args[0]["original_media_information"][0]["source_information"], information)
            self.assertEqual(second["source_sha256"], third["source_sha256"])
            self.assertNotEqual(second["website_sha256"], third["website_sha256"])

    def test_independent_planning_sees_shared_component_markup_and_changed_dependencies_invalidate_the_website_identity(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            shared = root / "shared"
            shared.mkdir()
            component = shared / "own.ts"
            component.write_text('export const button = "<button id=own>Öffnen</button>";')
            (shared / "own.css").write_text("button { color: blue; }")
            (shared / "unrelated.bin").write_bytes(b"own non-code bytes")
            files = shared_function_components(root)
            self.assertEqual([entry["path"] for entry in files], ["shared/own.css", "shared/own.ts"])
            self.assertIn("id=own", files[1]["content"])
            identity = function_website_identity("a" * 64, files)
            component.write_text('export const button = "<button id=new>Öffnen</button>";')
            self.assertNotEqual(function_website_identity("a" * 64, shared_function_components(root)), identity)
            self.assertNotEqual(function_website_identity("b" * 64, files), identity)

    def test_shared_component_loading_rejects_links_and_unbounded_files_instead_of_silently_omitting_their_behavior(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            self.assertEqual(shared_function_components(root), [])
            shared = root / "shared"
            shared.mkdir()
            target = root / "outside.ts"
            target.write_text("own private external data")
            linked = shared / "linked.ts"
            linked.symlink_to(target)
            with self.assertRaises(ValueError):
                shared_function_components(root)
            linked.unlink()
            target = shared / "oversized.ts"
            target.write_bytes(b"x" * 131073)
            with self.assertRaises(ValueError):
                shared_function_components(root)
