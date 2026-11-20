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
    def test_invalid_file_output_retries_once_without_applying_files_or_spending_another_quality_repair(self):
        application = Flask(__name__)
        application.config.update(CODEX_BINARY="own-codex", CODEX_TIMEOUT=240)
        before = self.workspace.files()
        feedback = {"step": "presentation", "issues": [{"path": "style.css", "code": "missing-gradient"}]}
        brief = {"task": "Behalte alle Originalinformationen", "validation_feedback": feedback}
        response = {"files": [], "delete": [], "media": []}
        for repeated in [False, True]:
            progress = self.progress()
            progress.state.update(stage="REPAIR_PENDING", repair_round=1)
            invalid = AgentFileLimitError("style.css", {"lines": 154})
            outcomes = [invalid, invalid if repeated else response]
            raw = {"files": [{"path": "style.css", "lines": ["body {color:blue}"] * 154}, {"path": "other.css", "lines": ["Unrelated candidate"]}]}
            (self.workspace.root / "agent-result.json").write_text(json.dumps(raw))
            with application.app_context(), patch("app.agent_generation.generate_changes", side_effect=outcomes) as generated:
                if repeated:
                    with self.assertRaises(SiteValidationError) as failure:
                        requested_changes(progress, self.workspace, brief, feedback)
                    self.assertEqual(failure.exception.feedback["issues"][0]["actual"], {"lines": 154})
                else:
                    self.assertEqual(requested_changes(progress, self.workspace, brief, feedback), response)
            self.assertEqual(generated.call_count, 2)
            retry = generated.call_args_list[1].args[1]
            self.assertEqual(retry["validation_feedback"], feedback)
            self.assertEqual(retry["agent_output_feedback"]["issues"][0]["limits"]["lines"], 150)
            self.assertTrue(retry["task"].startswith(brief["task"]))
            self.assertEqual(retry["agent_output_feedback"]["unapplied_candidate"]["files"], [raw["files"][0]])
            self.assertEqual((progress.state["repair_round"], progress.state["invalid_output_retries"]), (2, 1))
            self.assertEqual(self.workspace.files(), before)
            with application.app_context(), patch("app.agent_generation.generate_changes") as stopped, self.assertRaises(SiteValidationError):
                requested_changes(progress, self.workspace, brief, feedback)
            stopped.assert_not_called()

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
