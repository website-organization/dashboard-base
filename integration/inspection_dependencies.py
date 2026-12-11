import json
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app import create_app
from app.inspection_prerequisites import unexecuted_implementation_inspection
from app.website_correction_schema import inspection_areas
from app.website_inspection_parallel import parallel_inspection
from app.website_inspection_status import inspection_execution_status
from app.website_pipeline_state import initial_pipeline, pipeline_phase


class InspectionDependencyCases(TestCase):
    def run_inspection(self, context, browser):
        context = {"instructions": [], **context}
        progress = SimpleNamespace(state={"pipeline": initial_pipeline(6)}, brief={}, build_id=1)
        progress.save = lambda stage, **values: progress.state.update(stage=stage, **deepcopy(values))
        pipeline_phase(progress, 4)
        inherited = {"labels": inspection_areas, "capture": [], "mapping": [], "implementation": [{"problem": "Mapping fehlt"}]}
        mapping_error = {"problem": "Thumbnail statt Original", "status": "OPEN"}
        results = {
            "capture": {"status": "PASSED", "errors": []},
            "mapping": {"status": "FAILED", "errors": [mapping_error]},
        }
        with (
            create_app().app_context(),
            patch("app.website_inspection_parallel.project_agent_instructions", return_value="Prüfregeln"),
            patch("app.website_inspection_parallel.inspect_current_area", side_effect=lambda context, area, *args: results[area]),
        ):
            areas = parallel_inspection(progress, context, SimpleNamespace(), browser, {}, inherited)
        return areas, progress

    def test_unexecuted_implementation_skips_browser_without_failing_the_inspection_execution(self):
        context = {"results": {"2": {"data": {"execution_status": "BLOCKED", "blocked_reason": "Nicht ausgeführt: Mapping fehlt."}}}}
        browser = Mock(side_effect=AssertionError("Browser darf nicht starten"))
        areas, progress = self.run_inspection(context, browser)
        browser.assert_not_called()
        implementation = areas["implementation"]
        self.assertEqual(implementation["status"], "NOT_CHECKABLE")
        self.assertTrue(implementation["not_executed"])
        self.assertEqual(implementation["execution_errors"], [])
        self.assertEqual(implementation["inherited_phase_errors"], [{"problem": "Mapping fehlt"}])
        self.assertEqual(areas["mapping"]["errors"][0]["problem"], "Thumbnail statt Original")
        self.assertEqual(inspection_execution_status(areas), "COMPLETED")
        actions = progress.state["pipeline"]["rounds"][-1]["phases"]["4"]["actions"]
        record = next(action for action in actions if action["name"] == "inspection:implementation")
        self.assertEqual(record["status"], "NOT_CHECKABLE")
        self.assertTrue(json.loads(record["reason"])["not_executed"])
        self.assertEqual(progress.state["phase_results"]["1"]["4"]["areas"]["mapping"]["status"], "FAILED")

    def test_actual_browser_failure_remains_an_execution_error(self):
        context = {"results": {"2": {"data": {"files": [{"path": "index.html"}]}}}}
        browser = Mock(side_effect=ValueError("Browserprozess abgestürzt"))
        areas, _ = self.run_inspection(context, browser)
        browser.assert_called_once()
        self.assertEqual(areas["implementation"]["status"], "BLOCKED")
        self.assertIn("Browserprozess abgestürzt", areas["implementation"]["execution_errors"][0]["problem"])
        self.assertEqual(inspection_execution_status(areas), "FAILED")

    def test_legacy_mapping_failure_is_skipped_only_when_implementation_never_started(self):
        context = {"results": {"6": {"data": {"state": {"website_planning": {"MAPPING": {"status": "FAILED"}}}}}, "2": {"data": {}}}}
        self.assertTrue(unexecuted_implementation_inspection(context, [])["not_executed"])
        for state in (
            {"project_generation": {"goals": {"home": {"status": "FAILED"}}}},
            {"response": {"files": [{"path": "index.html"}]}},
        ):
            context["results"]["2"]["data"] = {"state": state}
            self.assertIsNone(unexecuted_implementation_inspection(context, []))
        context["results"]["2"]["data"] = {"files": [{"path": "index.html"}]}
        self.assertIsNone(unexecuted_implementation_inspection(context, []))
