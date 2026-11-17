from types import SimpleNamespace
from unittest.mock import patch

from app.generation_batches import generate_batches
from app.generation_scope import batch_context, generation_batch_bytes, generation_batch_size
from app.job_retry import build_retry_blocker
from app.source_routes import page_routes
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

    def test_first_batch_repairs_missing_entry_with_same_complete_section_and_preserves_all_pages(self):
        (self.workspace.site / "index.html").unlink()
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            self.assertIsNone(feedback)
            briefs.append(brief)
            return {"files": [], "delete": [], "media": []} if len(briefs) == 1 else self.response(brief)

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            request_generation(progress, self.workspace)
        self.assertEqual(len(briefs), 3)
        self.assertEqual(briefs[0]["generation_batch"], briefs[1]["generation_batch"])
        self.assertEqual(briefs[1]["validation_feedback"]["generation_batch"], briefs[0]["generation_batch"])
        self.assertEqual(briefs[1]["validation_feedback"]["returned_file_count"], 0)
        self.assertEqual(briefs[2]["generation_batch"]["start"], generation_batch_size)
        self.assertEqual(progress.state["generation_next_page"], len(progress.state["source"]["pages"]))
        self.assertEqual(set(self.workspace.files()), set(page_routes(progress.state["source"]).values()))

    def test_empty_later_section_cannot_advance_checkpoint_or_discard_earlier_pages(self):
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            briefs.append(brief)
            return {"files": [], "delete": [], "media": []} if len(briefs) == 2 else self.response(brief)

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual(len(briefs), 3)
        self.assertEqual(briefs[1]["generation_batch"], briefs[2]["generation_batch"])
        self.assertEqual(briefs[2]["validation_feedback"]["issues"], [{"path": "pages/page-13.html", "code": "batch-page-missing"}])
        self.assertEqual(len(self.workspace.files()), generation_batch_size + 1)

    def test_exhausted_initial_section_stays_retryable_without_candidate_and_never_switches_to_global_generation(self):
        (self.workspace.site / "index.html").unlink()
        progress = self.progress()
        with (
            patch("app.generation_batches.requested_changes", return_value={"files": [], "delete": [], "media": []}) as generated,
            self.assertRaises(SiteValidationError),
        ):
            request_generation(progress, self.workspace)
        self.assertEqual(generated.call_count, 3)
        self.assertEqual(progress.state["stage"], "VALIDATION_FAILED")
        self.assertEqual(progress.state["repair_round"], 2)
        self.assertNotIn("response", progress.state)
        build = SimpleNamespace(status="VALIDATION_FAILED", commit_sha=None, review=progress.state)
        self.assertIsNone(build_retry_blocker(build))
        tagged = progress.state["validation_error"]
        progress.state["validation_error"] = {key: value for key, value in tagged.items() if key != "generation_batch"}
        self.assertIsNone(build_retry_blocker(build))
        text = progress.state["source"]["pages"][0]["text"]
        progress.state["source"]["pages"][0]["text"] = []
        self.assertIsNotNone(build_retry_blocker(build))
        progress.state["source"]["pages"][0]["text"] = text
        progress.state["validation_error"] = tagged
        progress.state["generation_next_page"] = 1
        self.assertIsNotNone(build_retry_blocker(build))
        progress.state.update(generation_next_page=0, generation_repair_round=0, repair_round=0)
        feedback = progress.state["validation_error"]
        progress.state["generation_feedback"] = None
        with (
            patch("app.website_generation.requested_changes", side_effect=AssertionError("Global generation must not run")),
            patch("app.generation_batches.requested_changes", side_effect=lambda current, workspace, brief, feedback: self.response(brief)),
        ):
            request_generation(progress, self.workspace, feedback)
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size + 1)
        self.assertEqual(progress.state["generation_repair_round"], 0)
