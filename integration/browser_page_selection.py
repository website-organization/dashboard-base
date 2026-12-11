import json
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.website_browser_page_selection import select_browser_pages
from app.website_browser_plan import prepare_browser_programs
from app.website_browser_source_selection import selected_browser_files


def browser_target(identifier):
    page = {"id": identifier, "path": identifier + ".html", "title": identifier, "purpose": "Besucher informieren"}
    return {
        "page": page,
        "design": {"pages": [page], "image_positions": [], "improvements": []},
        "mapping": {"elements": [{"id": identifier + "-text", "treatment": "PRESERVE", "placements": [{"page_id": identifier}]}]},
        "functions": [],
        "requirements": ["page", "element:" + identifier + "-text"],
        "sample": {},
    }


class BrowserPageSelectionCases(TestCase):
    def test_selection_receives_only_overview_and_rejects_unknown_duplicate_or_empty_pages(self):
        context = {"round": 1, "results": {}}
        target = browser_target("home")
        target["mapping"]["elements"][0]["reason"] = "DETAILS" * 10000
        workspace = SimpleNamespace(inventory=Mock(return_value={"src/pages/home/main.tsx": 1}))

        def assess(prompt, schema, validate):
            self.assertNotIn("uniqueItems", schema["properties"]["page_ids"])
            encoded = json.dumps(prompt)
            self.assertNotIn("DETAILS", encoded)
            self.assertNotIn("website_files", prompt)
            self.assertLess(len(encoded), 5000)
            for selected in ([], ["unknown"], ["home", "home"]):
                with self.assertRaises(ValueError):
                    validate({"page_ids": selected, "selection_reason": "Stichprobe"})
            return validate({"page_ids": ["home"], "selection_reason": "Zentrale Besucheraufgabe"})

        with patch("app.website_browser_page_selection.assess_browser_plan", side_effect=assess):
            selected, reason = select_browser_pages(context, [target], workspace, [])
        self.assertEqual(selected, [target])
        self.assertEqual(reason, "Zentrale Besucheraufgabe")

    def test_code_selection_keeps_shared_dependencies_and_excludes_other_pages(self):
        files = [
            {"path": "src/main.tsx", "content": 'import "./components/Layout"; import "./pages/other/main";'},
            {"path": "src/components/Layout.tsx", "content": 'import "./layout.css";'},
            {"path": "src/components/layout.css", "content": "body { margin: 0; }"},
            {"path": "src/pages/home/main.tsx", "content": 'import "./copy.json";'},
            {"path": "src/pages/home/copy.json", "content": '["Hallo"]'},
            {"path": "src/pages/other/main.tsx", "content": "Other page"},
        ]
        selected = selected_browser_files(files, [browser_target("home")])
        self.assertEqual(selected, files[:-1])
        self.assertEqual(selected_browser_files(files[:-1], [browser_target("home")]), files[:-1])
        with self.assertRaisesRegex(ValueError, "tatsächliches Seitenmodul"):
            selected_browser_files(files, [browser_target("missing")])

    def test_detail_plan_loads_only_selected_pages_and_keeps_scope_validation(self):
        targets = [browser_target("home"), browser_target("other")]
        design = {"pages": [entry["page"] for entry in targets], "image_positions": [], "improvements": []}
        for target in targets:
            target["design"] = design
        files = [
            {"path": "src/pages/home/main.tsx", "content": "export default 1;"},
            {"path": "src/pages/other/main.tsx", "content": "UNSELECTED_CODE"},
        ]
        workspace = SimpleNamespace(snapshot=Mock(return_value=files))
        case = {
            "id": "heading",
            "description": "Überschrift",
            "widths": [1440, 390],
            "covers": ["page"],
            "steps": [{"kind": "text", "selector": "h1", "value": "Hallo", "attribute": ""}],
        }
        response = {"pages": {"home": {"cases": [case]}}, "selection_reason": "Zentrale Besucheraufgabe"}

        def materials(context, target, workspace, snapshot):
            self.assertEqual(target["page"]["id"], "home")
            return {"instructions": "Browserfälle planen", "context": {}, "website_files": snapshot}, {}, {}

        def assess(prompt, schema, validate):
            self.assertEqual(set(prompt["pages"]), {"home"})
            self.assertEqual([page["id"] for page in prompt["design"]["pages"]], ["home"])
            self.assertEqual(prompt["website_files"], files[:1])
            invalid = deepcopy(response)
            invalid["pages"]["home"]["cases"] = []
            with self.assertRaises(ValueError):
                validate(invalid)
            return validate(response)

        with (
            patch("app.website_browser_plan.select_browser_pages", return_value=(targets[:1], "Zentrale Besucheraufgabe")),
            patch("app.website_browser_plan.browser_program_prompt", side_effect=materials),
            patch("app.website_browser_plan.assess_browser_plan", side_effect=assess),
            patch("app.website_browser_plan.validate_browser_program", side_effect=lambda result, *arguments: result),
        ):
            pages = prepare_browser_programs({}, targets, workspace, [])
        self.assertEqual(set(pages), {"home"})
        self.assertEqual(pages["home"]["sample"]["mode"], "SAMPLE")
