from types import SimpleNamespace
from unittest.mock import patch

from app.generation_batches import generate_batches
from app.generation_scope import batch_context, generation_batch_bytes, generation_batch_size
from app.job_retry import build_retry_blocker
from app.test_cases.source_fixtures import source_page
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_generation import request_generation, saved_response
from app.website_validation import SiteValidationError


class GenerationBatchRepairCases(WorkspaceCase):
    def test_large_source_page_splits_batches_and_old_verified_scope_remains_retryable(self):
        progress = self.progress()
        previous = batch_context(progress.state)
        script = {"url": None, "text": "a" * generation_batch_bytes, "external": False}
        progress.state["source"]["pages"][0]["scripts"] = [script]
        feedback = {"step": "agent-output", "issues": [{"path": "index.html", "code": "batch-page-missing"}], "generation_batch": previous}
        progress.state["validation_error"] = feedback
        build = SimpleNamespace(status="VALIDATION_FAILED", commit_sha=None, review=progress.state)
        self.assertEqual(batch_context(progress.state)["end"], 1)
        self.assertIsNone(build_retry_blocker(build))
        briefs = []

        def generate(current, workspace, brief, feedback):
            briefs.append(brief)
            return self.response(brief)

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            request_generation(progress, self.workspace, feedback)
        self.assertEqual([brief["generation_batch"]["start"] for brief in briefs], [0, 1])
        self.assertEqual(briefs[0]["generation_batch"]["paths"], ["index.html"])
        self.assertEqual(briefs[0]["validation_feedback"]["generation_batch"], briefs[0]["generation_batch"])
        self.assertEqual(len(self.workspace.files()), len(progress.state["source"]["pages"]))
        self.assertEqual(progress.state["source"]["pages"][0]["scripts"], [script])

    def progress(self):
        pages = []
        for index in range(generation_batch_size + 1):
            url = f"https://own.example.invalid/{index}"
            pages.append({**source_page(f"<p>Seite {index}</p>", url), "aliases": [url]})
        state = {"source": {"pages": pages, "source_url": pages[0]["url"]}, "base_names": []}
        progress = SimpleNamespace(brief={"slug": "own-site"}, state=state, verify=lambda: None)
        progress.save = lambda stage, **values: state.update(stage=stage, **values)
        return progress

    def response(self, brief):
        files = [{"path": path, "content": "<p>Eigener Inhalt</p>"} for path in brief["generation_batch"]["paths"]]
        return {"files": files, "delete": [], "media": []}

    def test_missing_entry_is_left_for_the_unified_checks_without_repeating_implementation(self):
        (self.workspace.site / "index.html").unlink()
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            self.assertIsNone(feedback)
            briefs.append(brief)
            return {"files": [], "delete": [], "media": []} if len(briefs) == 1 else self.response(brief)

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            request_generation(progress, self.workspace)
        self.assertEqual([brief["generation_batch"]["start"] for brief in briefs], [0, generation_batch_size])
        self.assertEqual(progress.state["generation_next_page"], len(progress.state["source"]["pages"]))
        self.assertNotIn("index.html", self.workspace.files())

    def test_empty_later_section_preserves_earlier_pages_and_does_not_trigger_local_repair(self):
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            briefs.append(brief)
            return {"files": [], "delete": [], "media": []} if len(briefs) == 2 else self.response(brief)

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([brief["generation_batch"]["start"] for brief in briefs], [0, generation_batch_size])
        self.assertEqual(len(self.workspace.files()), generation_batch_size)
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size + 1)

    def test_failed_initial_section_is_recorded_while_later_sections_still_generate(self):
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            briefs.append(brief)
            if len(briefs) == 1:
                raise SiteValidationError({"step": "agent-output", "issues": [{"path": "index.html", "code": "invalid-file-response"}]})
            return self.response(brief)

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            request_generation(progress, self.workspace)
        self.assertEqual([brief["generation_batch"]["start"] for brief in briefs], [0, generation_batch_size])
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size + 1)
        self.assertEqual(len(progress.state["generation_failed_pages"]), generation_batch_size)
        self.assertEqual(len(progress.state["round_findings"]), 1)
        self.assertEqual(progress.state["round_findings"][0]["phase"], 2)
