from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.source_function_inventory import inventory_digest
from app.source_function_plan import page_function_plan
from app.test_cases.function_case_protocol import function_case


class SourceFunctionPlanCases(TestCase):
    def test_independent_planning_repairs_only_its_invalid_case_mapping_and_never_claims_a_browser_success(self):
        page = {"path": "index.html", "capabilities": [{"id": "p0:control0", "kind": "CONTROL", "source": {"tag": "button"}}]}
        invalid = {"capabilities": [{"id": "p0:control0", "status": "CASES_REQUIRED", "reason": "Originalfunktion", "case_ids": []}], "cases": []}
        valid = {
            "capabilities": [{"id": "p0:control0", "status": "CASES_REQUIRED", "reason": "Originalfunktion", "case_ids": ["calculate"]}],
            "cases": [function_case()],
        }
        original = deepcopy(page)
        components = [{"path": "shared/own.ts", "content": 'export const button = "<button id=calculate>Berechnen</button>";'}]
        with patch("app.source_function_plan.assess_source_functions", side_effect=[invalid, valid]) as model:
            result = page_function_plan(page, {"scripts": []}, [{"path": "index.html", "content": "Own page"}], components=components)
        self.assertEqual(result, valid)
        self.assertEqual(page, original)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(model.call_args_list[0].args[0]["shared_components"], components)
        feedback = model.call_args_list[1].args[0]["validation_feedback"]
        self.assertEqual(feedback["previous_response"], invalid)
        self.assertIn("Prüfnachweis", feedback["message"])
        self.assertNotIn("PASSED", str(result))

    def test_only_identical_support_scripts_are_reused_and_changed_code_requires_new_independent_analysis(self):
        script = {"url": "https://own.example.invalid/library.js", "text": "own library", "external": False}
        page = {"path": "index.html", "capabilities": [{"id": "p0:script0", "kind": "SCRIPT", "source": script}]}
        answer = {"capabilities": [{"id": "p0:script0", "status": "SUPPORT_ONLY", "reason": "Reine Bibliothek", "case_ids": []}], "cases": []}
        cache = {}
        with patch("app.source_function_plan.assess_source_functions", return_value=answer) as model:
            page_function_plan(page, {}, [], cache)
        model.assert_called_once()
        inline = {"path": "index.html", "capabilities": [{"id": "p0:script0", "kind": "SCRIPT", "source": {**script, "url": None}}]}
        cache[inventory_digest(inline["capabilities"][0]["source"])] = "Ungeprüfter fremder Kontext"
        with patch("app.source_function_plan.assess_source_functions", return_value=answer) as model:
            self.assertEqual(page_function_plan(inline, {}, [], cache), answer)
        model.assert_called_once()
        second = {"path": "pages/page-2.html", "capabilities": [{"id": "p1:script0", "kind": "SCRIPT", "source": deepcopy(script)}]}
        with patch("app.source_function_plan.assess_source_functions") as model:
            result = page_function_plan(second, {}, [], cache)
        model.assert_not_called()
        self.assertEqual(result["capabilities"][0]["id"], "p1:script0")
        second["capabilities"][0]["source"]["text"] += " changed"
        unsupported = {"capabilities": [{"id": "p1:script0", "status": "UNSUPPORTED", "reason": "Neue Serverfunktion", "case_ids": []}], "cases": []}
        with patch("app.source_function_plan.assess_source_functions", return_value=unsupported) as model:
            self.assertEqual(page_function_plan(second, {}, [], cache)["capabilities"][0]["status"], "UNSUPPORTED")
        model.assert_called_once()
