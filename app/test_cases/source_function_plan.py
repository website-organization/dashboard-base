from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.source_function_inventory import inventory_digest
from app.source_function_plan import page_function_plan, prepare_source_function_plans
from app.test_cases.function_case_protocol import function_case


def planning_fixture():
    files = {"index.html": b"first", "pages/page-2.html": b"second", "main.ts": b"shared"}
    pages = [
        {
            "url": "https://original.example/" + suffix,
            "text": [suffix],
            "links": [],
            "media": [{"url": "https://original.example/image.jpg"}] if not suffix else [],
            "interactive_elements": [{"tag": "button", "attributes": {}}],
            "behavior_version": 3,
        }
        for suffix in ["", "second"]
    ]
    state = {
        "source": {"pages": pages},
        "media_library": [{"url": pages[0]["media"][0]["url"], "source_information": {"kind": "TEXT_GRAPHIC", "texts": ["Original"]}}],
        "source_downloads": [{"url": "https://original.example/original.pdf", "filename": "original.pdf", "sha256": "a" * 64}],
    }
    pages[0]["interactive_elements"].append({"tag": "a", "attributes": {"href": state["source_downloads"][0]["url"], "download": "true"}})
    workspace = SimpleNamespace(
        files=lambda text_only=False: files.copy(), fingerprint=lambda: inventory_digest({key: value.hex() for key, value in files.items()})
    )
    progress = SimpleNamespace(state=state, verify=Mock(), save=lambda stage, **values: state.update(values))
    return files, workspace, progress


def planned_page(page, *arguments):
    case = function_case(page["path"])
    downloads = [entry for entry in page["capabilities"] if entry.get("source", {}).get("tag") == "a"]
    case["steps"][1:1] = [{"kind": "download", "selector": "#download", "value": entry["id"], "attribute": ""} for entry in downloads]
    return {
        "capabilities": [
            {"id": entry["id"], "status": "CASES_REQUIRED", "reason": "Originalaktion", "case_ids": ["calculate"]} for entry in page["capabilities"]
        ],
        "cases": [case],
    }


class SourceFunctionPlanCases(TestCase):
    def test_changed_input_replans_only_affected_pages_and_never_reuses_browser_results(self):
        changes = [("unchanged", 0), ("page", 1), ("source", 1), ("facts", 1), ("component", 2), ("script", 2)]
        changes += [("planner", 2), ("legacy", 2), ("legacy_same", 0), ("download", 1), ("rebuild", 1)]
        for change, expected in changes:
            files, workspace, progress = planning_fixture()
            components = [{"path": "shared/example.ts", "content": "original"}]
            bindings, approved = {}, {}
            with (
                self.subTest(change=change),
                patch("app.source_function_plan.page_function_plan", side_effect=planned_page) as model,
                patch("app.function_planning_state.rebuild_planning_identity", side_effect=lambda review, bindings=bindings: bindings or None),
                patch("app.source_function_plan.function_rebuild_plan", side_effect=lambda review, index, approved=approved: approved.get(index)),
            ):
                prepare_source_function_plans(progress, workspace, components)
                self.assertEqual(model.call_count, 2)
                previous_planner = progress.state["function_planning"]["planner_sha256"]
                model.reset_mock()
                if change == "page":
                    files["index.html"] += b" changed"
                elif change == "source":
                    progress.state["source"]["pages"][0]["text"].append("Original changed")
                elif change == "facts":
                    progress.state["media_library"][0]["source_information"]["texts"].append("Additional original")
                elif change == "component":
                    components[0]["content"] += " changed"
                elif change == "script":
                    files["main.ts"] += b" changed"
                elif change == "planner":
                    progress.state["function_planning"]["planner_sha256"] = "0" * 64
                elif change == "download":
                    progress.state["source_downloads"][0]["filename"] = "changed.pdf"
                elif change == "rebuild":
                    bindings["records"], approved[0] = {"0": "changed"}, {"plan": {"layout": "Approved equivalent replacement"}}
                elif change in {"legacy", "legacy_same"}:
                    progress.state["function_planning"].pop("page_inputs")
                    if change == "legacy":
                        files["assets/unrelated.png"] = b"new binary"
                result = prepare_source_function_plans(progress, workspace, components)
                self.assertEqual(model.call_count, expected)
                if change == "rebuild":
                    self.assertNotEqual(result["planner_sha256"], previous_planner)
                self.assertTrue(result["complete"])
                self.assertEqual(set(result["page_inputs"]), {"0", "1"})
                self.assertNotIn("source_functions", progress.state)
                self.assertNotIn("PASSED", str(result))

    def test_reused_page_still_requires_complete_valid_case_mapping(self):
        files, workspace, progress = planning_fixture()
        with patch("app.source_function_plan.page_function_plan", side_effect=planned_page):
            prepare_source_function_plans(progress, workspace)
        progress.state["function_planning"]["pages"]["0"]["capabilities"][0]["case_ids"] = ["missing"]
        files["assets/new.png"] = b"unrelated"
        with patch("app.source_function_plan.page_function_plan") as model, self.assertRaisesRegex(ValueError, "Fallverweise"):
            prepare_source_function_plans(progress, workspace)
        model.assert_not_called()

    def test_independent_planning_repairs_only_its_invalid_case_mapping_and_never_claims_a_browser_success(self):
        page = {"path": "index.html", "capabilities": [{"id": "p0:control0", "kind": "CONTROL", "source": {"tag": "button"}}]}
        invalid = {"capabilities": [{"id": "p0:control0", "status": "CASES_REQUIRED", "reason": "Originalfunktion", "case_ids": []}], "cases": []}
        valid = {
            "capabilities": [{"id": "p0:control0", "status": "CASES_REQUIRED", "reason": "Originalfunktion", "case_ids": ["calculate"]}],
            "cases": [function_case()],
        }
        original = deepcopy(page)
        components = [{"path": "shared/own.ts", "content": 'export const button = "<button id=calculate>Berechnen</button>";'}]
        with patch("app.function_plan_assessment.assess_source_functions", side_effect=[invalid, valid]) as model:
            result = page_function_plan(page, {"scripts": []}, [], components=components, approved_rebuild_plan={"plan": "Own approved plan"})
        self.assertEqual(result, valid)
        self.assertEqual(page, original)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(model.call_args_list[0].args[0]["shared_components"], components)
        self.assertEqual(model.call_args_list[0].args[0]["approved_rebuild_plan"], {"plan": "Own approved plan"})
        feedback = model.call_args_list[1].args[0]["validation_feedback"]
        self.assertEqual(feedback["previous_response"], invalid)
        self.assertIn("Prüfnachweis", feedback["message"])
        self.assertNotIn("PASSED", str(result))

    def test_only_identical_support_scripts_are_reused_and_changed_code_requires_new_independent_analysis(self):
        script = {"url": "https://own.example.invalid/library.js", "text": "own library", "external": False}
        page = {"path": "index.html", "capabilities": [{"id": "p0:script0", "kind": "SCRIPT", "source": script}]}
        answer = {"capabilities": [{"id": "p0:script0", "status": "SUPPORT_ONLY", "reason": "Reine Bibliothek", "case_ids": []}], "cases": []}
        cache = {}
        with patch("app.function_plan_assessment.assess_source_functions", return_value=answer) as model:
            page_function_plan(page, {}, [], cache)
        model.assert_called_once()
        inline = {"path": "index.html", "capabilities": [{"id": "p0:script0", "kind": "SCRIPT", "source": {**script, "url": None}}]}
        cache[inventory_digest(inline["capabilities"][0]["source"])] = "Ungeprüfter fremder Kontext"
        with patch("app.function_plan_assessment.assess_source_functions", return_value=answer) as model:
            self.assertEqual(page_function_plan(inline, {}, [], cache), answer)
        model.assert_called_once()
        second = {"path": "pages/page-2.html", "capabilities": [{"id": "p1:script0", "kind": "SCRIPT", "source": deepcopy(script)}]}
        with patch("app.function_plan_assessment.assess_source_functions") as model:
            result = page_function_plan(second, {}, [], cache)
        model.assert_not_called()
        self.assertEqual(result["capabilities"][0]["id"], "p1:script0")
        second["capabilities"][0]["source"]["text"] += " changed"
        unsupported = {"capabilities": [{"id": "p1:script0", "status": "UNSUPPORTED", "reason": "Neue Serverfunktion", "case_ids": []}], "cases": []}
        with patch("app.function_plan_assessment.assess_source_functions", return_value=unsupported) as model:
            self.assertEqual(page_function_plan(second, {}, [], cache)["capabilities"][0]["status"], "UNSUPPORTED")
        model.assert_called_once()
