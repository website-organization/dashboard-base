import hashlib
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from flask import Flask

from app.agent_generation import requested_changes
from app.generation_component_contracts import generation_component_contracts
from app.website_validation import SiteValidationError


class GenerationComponentContractCases(TestCase):
    def fixture(self):
        components = [
            {"path": "shared/panorama.ts", "content": "export function mountPanorama() {}"},
            {"path": "shared/panorama-types.ts", "content": "export interface PanoramaMessages { pauseMotion?: string; resumeMotion?: string; }"},
            {"path": "shared/unrelated.ts", "content": "Unrelated code"},
        ]
        return {"panorama_bindings": [{"page": "pages/page-7.html"}], "rebuild_plan": {"status": "APPROVED", "materials": {"components": components}}}

    def test_initial_and_bounded_repair_receive_exact_reviewed_component_types_instead_of_guessed_field_names(self):
        state = self.fixture()
        progress = SimpleNamespace(state=state, verify=lambda: None)
        progress.save = lambda stage, **values: state.update(stage=stage, **values)
        application = Flask(__name__)
        application.config.update(CODEX_BINARY="own-test-codex", CODEX_TIMEOUT=30)
        with application.app_context(), patch("app.agent_generation.generate_changes", return_value={}) as generate:
            for feedback in [None, {"step": "lint", "issues": [{"path": "pages/page-7.ts", "code": "TS2353"}]}]:
                requested_changes(progress, object(), {"shared_component_contracts": ["untrusted override"]}, feedback)
                contracts = generate.call_args.args[1]["shared_component_contracts"]
                self.assertEqual(len(contracts), 2)
                actual = next(entry for entry in contracts if entry["path"].endswith("-types.ts"))
                self.assertIn("pauseMotion", actual["content"])
                self.assertEqual(actual["sha256"], hashlib.sha256(actual["content"].encode()).hexdigest())
            self.assertEqual(state["repair_round"], 1)
            state["repair_round"] = 2
            with self.assertRaises(SiteValidationError):
                requested_changes(progress, object(), {}, {"step": "lint", "issues": []})
            self.assertEqual(generate.call_count, 2)

    def test_missing_partial_or_unapproved_component_contracts_do_not_become_invented_approved_types(self):
        self.assertEqual(generation_component_contracts({}), [])
        state = self.fixture()
        state["rebuild_plan"]["status"] = "BLOCKED"
        self.assertEqual(generation_component_contracts(state), [])
        for change in [{"partial": True}, {"content": ""}, {"path": "shared/foreign-types.ts"}]:
            state = self.fixture()
            state["rebuild_plan"]["materials"]["components"][1].update(change)
            with self.assertRaises(ValueError):
                generation_component_contracts(state)
