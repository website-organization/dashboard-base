import json
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from app.agent_errors import CodexOutputLimit, cli_failure
from app.agent_files import AgentFileLimitError
from app.agent_generation import requested_changes
from app.agent_invalid_candidate import unapplied_agent_candidate
from app.generation_batches import generate_batches
from app.test_cases.source_fixtures import source_page
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_generation import saved_response
from app.website_validation import SiteValidationError


class GenerationOutputLimitCases(WorkspaceCase):
    def test_invalid_file_output_returns_bounded_feedback_without_an_internal_retry_or_applying_files(self):
        application = Flask(__name__)
        application.config.update(CODEX_BINARY="own-codex", CODEX_TIMEOUT=240)
        before, progress = self.workspace.files(), self.progress()
        raw = {"files": [{"path": "style.css", "lines": ["body {color:blue}"] * 154}]}
        (self.workspace.root / "agent-result.json").write_text(json.dumps(raw))
        invalid = AgentFileLimitError("style.css", {"lines": 154})
        with (
            application.app_context(),
            patch("app.agent_generation.generate_changes", side_effect=invalid) as generated,
            self.assertRaises(SiteValidationError) as failure,
        ):
            requested_changes(progress, self.workspace, {"task": "Erhalte alle Originalinformationen"}, None)
        generated.assert_called_once()
        issue = failure.exception.feedback["issues"][0]
        self.assertEqual(issue["actual"], {"lines": 154})
        self.assertEqual(issue["limits"]["lines"], 150)
        self.assertEqual(failure.exception.feedback["unapplied_candidate"]["files"], raw["files"])
        self.assertNotIn("repair_round", progress.state)
        self.assertEqual(self.workspace.files(), before)

    def test_invalid_candidate_feedback_keeps_own_templates_and_omits_linked_or_oversized_files(self):
        result = self.workspace.root / "agent-result.json"
        own = {
            "pages": {
                "index.html": ["{{include:header}}", "<main>Own candidate</main>"],
                "index-part-2.html": ["{{include:header}}", "<main>Own continuation</main>"],
                "other.html": ["Unrelated"],
            },
            "files": [{"path": "index.css", "lines": ["body {color:blue}"]}, {"path": "other.css", "lines": ["Unrelated"]}],
            "templates": [{"name": "header", "lines": ["<header>Own</header>"]}, {"name": "other", "lines": ["Unrelated"]}],
        }
        result.write_text(json.dumps(own))
        candidate = unapplied_agent_candidate(self.workspace, "index.html")
        self.assertEqual(candidate["pages"], {key: value for key, value in own["pages"].items() if key != "other.html"})
        self.assertEqual(candidate["files"], [own["files"][0]])
        self.assertEqual(candidate["templates"], [own["templates"][0]])
        self.assertEqual(unapplied_agent_candidate(self.workspace, "index-part-2.html"), candidate)
        result.write_text(json.dumps({"pages": {"index.html": ["x" * 65537]}}))
        self.assertIsNone(unapplied_agent_candidate(self.workspace, "index.html"))
        result.unlink()
        target = self.directory / "outside-response.json"
        target.write_text(json.dumps(own))
        result.symlink_to(target)
        self.assertIsNone(unapplied_agent_candidate(self.workspace, "index.html"))

    def progress(self):
        pages = [source_page(f"<p>Seite {index}</p>", f"https://own.example.invalid/{index}") for index in range(13)]
        state = {"source": {"source_url": pages[0]["url"], "pages": pages}, "base_names": [], "generation_batch_limit": 2}
        progress = SimpleNamespace(brief={"slug": "own-site"}, state=state, verify=lambda: None)
        progress.save = lambda stage, **values: state.update(stage=stage, **values)
        return progress

    def test_output_limit_records_failed_scope_and_continues_remaining_batches_without_local_splitting(self):
        progress, scopes = self.progress(), []

        def generate(current, workspace, brief, feedback):
            scopes.append(brief["generation_batch"])
            if len(scopes) == 1:
                raise cli_failure(BytesIO(b"ERROR: Incomplete response returned, reason: max_output_tokens\n"))
            files = [{"path": path, "content": "<p>Eigene Seite</p>"} for path in brief["generation_batch"]["paths"]]
            return {"files": files, "delete": [], "media": []}

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([(scope["start"], scope["end"]) for scope in scopes[:2]], [(0, 2), (2, 4)])
        self.assertEqual(progress.state["generation_batch_limit"], 2)
        self.assertNotIn("generation_output_reductions", progress.state)
        self.assertEqual(len(progress.state["generation_failed_pages"]), 2)
        self.assertEqual(progress.state["generation_next_page"], 13)
        self.assertEqual(len(self.workspace.files()), 12)

    def test_single_page_output_limits_are_recorded_once_per_page_without_an_internal_retry_loop(self):
        progress = self.progress()
        progress.state["generation_batch_limit"] = 1
        with patch("app.generation_batches.requested_changes", side_effect=CodexOutputLimit) as generate:
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual(generate.call_count, 13)
        self.assertEqual(progress.state["generation_next_page"], 13)
        self.assertEqual(len(progress.state["generation_failed_pages"]), 13)
        self.assertEqual(len(progress.state["round_findings"]), 13)
        self.assertEqual(set(progress.state["response"]["delete"]), set())
