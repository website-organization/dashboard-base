from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from app.agent_errors import CodexOutputLimit, cli_failure
from app.generation_batches import generate_batches
from app.test_cases.source_fixtures import source_page
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_generation import saved_response


class GenerationOutputLimitCases(WorkspaceCase):
    def progress(self):
        pages = [source_page(f"<p>Seite {index}</p>", f"https://own.example.invalid/{index}") for index in range(13)]
        state = {"source": {"source_url": pages[0]["url"], "pages": pages}, "base_names": [], "generation_batch_limit": 2}
        progress = SimpleNamespace(brief={"slug": "own-site"}, state=state, verify=lambda: None)
        progress.save = lambda stage, **values: state.update(stage=stage, **values)
        return progress

    def test_output_limit_splits_current_batch_and_preserves_every_source_page(self):
        progress, scopes = self.progress(), []

        def generate(current, workspace, brief, feedback):
            scopes.append(brief["generation_batch"])
            if len(scopes) == 1:
                raise cli_failure(BytesIO(b"ERROR: Incomplete response returned, reason: max_output_tokens\n"))
            files = [{"path": path, "content": "<p>Eigene Seite</p>"} for path in brief["generation_batch"]["paths"]]
            return {"files": files, "delete": [], "media": []}

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual((scopes[0]["start"], scopes[0]["end"]), (0, 2))
        self.assertEqual((scopes[1]["start"], scopes[1]["end"]), (0, 1))
        self.assertEqual(progress.state["generation_batch_limit"], 1)
        self.assertEqual(progress.state["generation_output_reductions"], 1)
        self.assertEqual(progress.state["generation_next_page"], 13)
        self.assertEqual(len(self.workspace.files()), 13)
        self.assertEqual(progress.state["stage"], "GENERATED")

    def test_single_page_output_limit_stops_without_inventing_progress_or_looping(self):
        progress = self.progress()
        progress.state["generation_batch_limit"] = 1
        with (
            patch("app.generation_batches.requested_changes", side_effect=CodexOutputLimit) as generate,
            self.assertRaises(CodexOutputLimit),
        ):
            generate_batches(progress, self.workspace, saved_response)
        generate.assert_called_once()
        self.assertNotIn("generation_next_page", progress.state)
        self.assertNotIn("response", progress.state)
