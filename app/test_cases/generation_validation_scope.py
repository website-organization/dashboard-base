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
        state = {"source": source, "base_names": [], "pipeline": {"round": 1}}
        progress = SimpleNamespace(state=state, brief={"slug": "own-site"}, verify=lambda: None)
        progress.save = lambda stage, **values: state.update(stage=stage, **values)
        return progress

    def failure(self):
        return SiteValidationError({"step": "agent-output", "issues": [{"path": "index.html", "code": "file-limits", "actual": {"lines": 159}}]})

    def test_file_limit_findings_preserve_the_batch_and_retry_only_failed_pages_in_the_next_round(self):
        progress, contexts = self.progress(), []

        def generate(current, workspace, brief, feedback):
            contexts.append(brief["generation_batch"])
            if len(contexts) == 1:
                raise self.failure()
            return {"files": [{"path": path, "content": "<p>Original</p>"} for path in brief["generation_batch"]["paths"]], "delete": []}

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
            self.assertEqual([(value["start"], value["end"]) for value in contexts], [(0, 12), (12, 13)])
            self.assertEqual(progress.state["generation_next_page"], 13)
            self.assertEqual(len(progress.state["generation_failed_pages"]), 12)
            progress.state["pipeline"]["round"] = 2
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([(value["start"], value["end"]) for value in contexts], [(0, 12), (12, 13), (0, 12)])
        self.assertEqual(progress.state["generation_failed_pages"], {})
        self.assertEqual(len(self.workspace.files()), 13)
        finding = progress.state["round_findings"][0]
        self.assertEqual(finding["phase"], 2)
        self.assertEqual(finding["feedback"]["cause"]["issues"][0]["actual"]["lines"], 159)

    def test_all_failed_batches_are_recorded_without_a_local_repair_loop_or_discarding_existing_files(self):
        progress, contexts, original = self.progress(), [], self.workspace.files()

        def generate(current, workspace, brief, feedback):
            contexts.append(brief["generation_batch"])
            raise self.failure()

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([(value["start"], value["end"]) for value in contexts], [(0, 12), (12, 13)])
        self.assertEqual(len(progress.state["round_findings"]), 2)
        self.assertEqual(len(progress.state["generation_failed_pages"]), 13)
        self.assertNotIn("generation_repair_round", progress.state)
        self.assertEqual(progress.state["generation_next_page"], 13)
        self.assertEqual(self.workspace.files(), original)
