from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.rebuild_parallel_proposals import execute_rebuild_scope, ready_rebuild_waves
from app.website_pipeline_state import pipeline_phase
from integration.pipeline_round_contracts import RecordedProgress


class PipelineScopeRecoveryCases(TestCase):
    def test_invalid_scope_does_not_prevent_independent_page_planning(self):
        progress = RecordedProgress()
        pipeline_phase(progress, 1)
        contexts = SimpleNamespace(verified_plans={}, page=lambda index: {"page_index": index})
        state = {"pages": {}, "proposal_candidates": {}, "pending_dependencies": []}
        visited = []

        def plan(progress, contexts, context, prior, state, key):
            visited.append(key)
            if key == "0":
                raise ValueError("Own invalid scope")
            state["pages"][key] = {"status": "PLANNED"}

        with patch("app.rebuild_parallel_proposals.required_rebuild_pages", return_value=[]):
            execute_rebuild_scope(progress, contexts, {}, state, plan, 0)
            execute_rebuild_scope(progress, contexts, {}, state, plan, 1)
        self.assertEqual(visited, ["0", "1"])
        self.assertEqual(state["pages"], {"1": {"status": "PLANNED"}})
        self.assertIn("Own invalid scope", state["failed_attempts"]["0"]["validation_error"])
        self.assertEqual(progress.state["round_findings"][0]["action"], "rebuild_scope_0")

    def test_unrelated_page_is_scheduled_before_a_cycle_and_cycle_scopes_remain_visible(self):
        dependencies = {0: [1], 1: [0], 2: []}
        with patch("app.rebuild_parallel_proposals.required_rebuild_pages", side_effect=lambda context, page: dependencies[page]):
            waves = list(ready_rebuild_waves(SimpleNamespace(), [0, 1, 2], 2))
        self.assertEqual(waves[0], [2])
        self.assertEqual([page for wave in waves for page in wave], [2, 0, 1])
