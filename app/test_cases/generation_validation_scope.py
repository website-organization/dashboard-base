from types import SimpleNamespace
from unittest.mock import patch

from app.generation_batches import generate_batches
from app.generation_scope import generation_batch_size
from app.test_cases.source_fixtures import source_page
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_snapshot import saved_response
from app.website_validation import SiteValidationError


class GenerationValidationScopeCases(WorkspaceCase):
    def progress(self):
        pages = [source_page(f"<p>Original {index}</p>", f"https://own.invalid/{index}") for index in range(generation_batch_size + 1)]
        source = {"source_url": pages[0]["url"], "pages": pages}
        state = {"source": source, "base_names": []}
        progress = SimpleNamespace(state=state, brief={"slug": "own-site"}, verify=lambda: None)
        progress.save = lambda stage, **values: state.update(stage=stage, **values)
        return progress

    def failure(self):
        return SiteValidationError({"step": "agent-output", "issues": [{"path": "index.html", "code": "file-limits", "actual": {"lines": 159}}]})

    def test_file_limit_repair_narrows_only_its_pending_scope_and_restores_batch_size_after_real_progress(self):
        progress, contexts = self.progress(), []

        def generate(current, workspace, brief, feedback):
            contexts.append(brief["generation_batch"])
            if len(contexts) == 1:
                raise self.failure()
            if len(contexts) == 2:
                self.assertEqual(progress.state["generation_repair_round"], 1)
                self.assertEqual(brief["validation_feedback"]["issues"][0]["actual"]["lines"], 159)
            return {"files": [{"path": path, "content": "<p>Original</p>"} for path in brief["generation_batch"]["paths"]], "delete": []}

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([(value["start"], value["end"]) for value in contexts], [(0, 12), (0, 1), (1, 13)])
        self.assertEqual(progress.state["generation_validation_reductions"], 1)
        self.assertEqual(progress.state["generation_batch_limit"], generation_batch_size)
        self.assertIsNone(progress.state["generation_batch_restore_limit"])
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size + 1)
        self.assertEqual(progress.state["stage"], "GENERATED")

    def test_narrowing_keeps_the_same_bounded_repair_budget_and_never_advances_a_failed_cursor(self):
        progress, contexts, original = self.progress(), [], self.workspace.files()

        def generate(current, workspace, brief, feedback):
            contexts.append(brief["generation_batch"])
            raise self.failure()

        with patch("app.generation_batches.requested_changes", side_effect=generate), self.assertRaises(SiteValidationError):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([(value["start"], value["end"]) for value in contexts], [(0, 12), (0, 1), (0, 1)])
        self.assertEqual(progress.state["generation_repair_round"], 2)
        self.assertEqual(progress.state["repair_round"], 2)
        self.assertEqual(progress.state["stage"], "VALIDATION_FAILED")
        self.assertEqual(progress.state.get("generation_next_page", 0), 0)
        self.assertEqual(self.workspace.files(), original)
