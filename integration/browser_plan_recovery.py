from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.agent_errors import CodexTimeout
from app.website_browser_plan import prepare_browser_programs
from app.website_browser_plan_repair import assess_browser_plan
from integration.browser_page_selection import browser_target


class BrowserPlanRecoveryCases(TestCase):
    def test_completed_page_plan_survives_timeout_and_is_reused(self):
        targets = [browser_target("home"), browser_target("other")]
        files = [{"path": f"src/pages/{target['page']['id']}/main.tsx", "content": "export default 1;"} for target in targets]
        workspace = SimpleNamespace(snapshot=Mock(return_value=files))
        state, progress = {}, SimpleNamespace(save=Mock())
        case = {
            "id": "heading",
            "description": "Überschrift",
            "widths": [1440],
            "covers": ["page"],
            "steps": [{"kind": "text", "selector": "h1", "value": "Hallo", "attribute": ""}],
        }
        failure = [True]
        calls = []

        def materials(context, target, workspace, snapshot):
            self.assertEqual(len(snapshot), 1)
            return {"instructions": "Planen", "context": {}, "website_files": snapshot}, {}, {}

        def assess(prompt, schema, validate):
            identifier = next(iter(prompt["pages"]))
            calls.append(identifier)
            self.assertEqual(set(prompt["pages"]), {identifier})
            if identifier == "other" and failure[0]:
                raise CodexTimeout("timeout")
            return validate({"pages": {identifier: {"cases": [case]}}, "selection_reason": "Stichprobe"})

        with (
            patch("app.website_browser_plan.select_browser_pages", return_value=(targets, "Stichprobe")) as selection,
            patch("app.website_browser_plan.browser_program_prompt", side_effect=materials),
            patch("app.website_browser_plan.assess_browser_plan", side_effect=assess),
            patch("app.website_browser_plan.validate_browser_program", side_effect=lambda result, *args: result),
        ):
            with self.assertRaises(CodexTimeout):
                prepare_browser_programs({}, targets, workspace, [], progress, state)
            self.assertEqual(set(state["planning"]["pages"]), {"home"})
            failure[0] = False
            pages = prepare_browser_programs({}, targets, workspace, [], progress, state)
            self.assertEqual(set(pages), {"home", "other"})
            self.assertEqual(calls, ["home", "other", "other"])
            selection.assert_called_once()
            self.assertGreaterEqual(progress.save.call_count, 3)

    def test_timeout_retries_only_the_current_model_call(self):
        response = {"cases": ["one"]}
        with patch("app.website_browser_plan_repair.assess_inspection", side_effect=[CodexTimeout("timeout"), response]) as assess:
            self.assertEqual(assess_browser_plan({}, {}, lambda value: value), response)
            self.assertEqual(assess.call_count, 2)
