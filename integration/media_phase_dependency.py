from copy import deepcopy
from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.website_pipeline_state import initial_pipeline, pipeline_phase
from app.website_project_phase_execution import execute_project_phase


class MediaPhaseDependencyCases(TestCase):
    def progress(self, mapping):
        stages = {"MAPPING": mapping} if mapping else {}
        state = {
            "pipeline": initial_pipeline(6),
            "independent_website": True,
            "phase_results": {"1": {"6": {"data": {"state": {"website_planning": stages}}, "findings": []}}},
            "round_findings": [{"phase": 6, "action": "phase_execution", "feedback": {"issues": [{"message": "Mappingfehler"}]}}],
        }
        progress = SimpleNamespace(state=state, brief={"slug": "own-media-dependency"}, payload={}, build_id=1)
        progress.save = lambda stage, **values: progress.state.update(stage=stage, **deepcopy(values))
        pipeline_phase(progress, 6)
        progress.state["pipeline"]["rounds"][-1]["phases"]["6"]["status"] = "FAILED"
        return progress

    def test_missing_failed_or_stale_mapping_blocks_media_and_implementation_without_starting_work(self):
        for phase, mapping in product((9, 2), (None, {"round": 1, "status": "FAILED"}, {"round": 0, "status": "COMPLETED"})):
            with self.subTest(phase=phase, mapping=mapping):
                progress = self.progress(mapping)
                original_findings = deepcopy(progress.state["round_findings"])
                workspace = SimpleNamespace(select_phase=Mock())
                with (
                    patch("app.website_project_phase_execution.initial_iteration_phase") as execute,
                    patch("app.website_project_phase_execution.project_agent_instructions") as instructions,
                ):
                    result = execute_project_phase(progress, workspace, None, phase)
                    execute.assert_not_called()
                    instructions.assert_not_called()
                    self.assertEqual(result["data"]["execution_status"], "BLOCKED")
                    self.assertEqual(result["findings"], [])
                    record = progress.state["pipeline"]["rounds"][-1]["phases"][str(phase)]
                    self.assertEqual(record["status"], "BLOCKED")
                    self.assertIn("Mapping", record["reason"])
                    self.assertFalse(record.get("actions"))
                    self.assertEqual(progress.state["round_findings"], original_findings)
                    record["finished_at"], record["status"] = None, "RUNNING"
                    self.assertEqual(execute_project_phase(progress, workspace, None, phase), result)
                    execute.assert_not_called()
                    self.assertEqual(progress.state["pipeline"]["rounds"][-1]["phases"][str(phase)]["status"], "BLOCKED")

    def test_completed_mapping_with_no_media_orders_allows_a_successful_empty_phase(self):
        progress = self.progress({"round": 1, "status": "COMPLETED", "data": {"media_orders": []}})
        workspace = SimpleNamespace(select_phase=Mock())
        prepared = {"media_preparation": {"media": {}}, "prepared_media_bindings": []}
        with (
            patch("app.website_project_phase_execution.initial_iteration_phase", return_value=prepared) as execute,
            patch("app.website_project_phase_execution.project_agent_instructions", return_value="Medienregeln"),
        ):
            result = execute_project_phase(progress, workspace, None, 9)
        execute.assert_called_once()
        self.assertEqual(result["findings"], [])
        self.assertEqual(progress.state["pipeline"]["rounds"][-1]["phases"]["9"]["status"], "PASSED")
