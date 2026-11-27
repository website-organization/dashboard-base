from types import SimpleNamespace
from unittest.mock import patch

from app.generation_batches import generate_batches
from app.generation_scope import generation_batch_size
from app.media_references import check_media_references
from app.test_cases.source_fixtures import source_page
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_snapshot import saved_response
from app.website_validation import SiteValidationError


class GenerationMediaPreflightCases(WorkspaceCase):
    def progress(self):
        pages = [source_page(f"<p>Original {index}</p>", f"https://own.invalid/{index}") for index in range(generation_batch_size + 1)]
        source = {"source_url": pages[0]["url"], "pages": pages}
        state = {"source": source, "base_names": []}
        progress = SimpleNamespace(state=state, brief={"slug": "own-site"}, verify=lambda: None)
        progress.save = lambda stage, **values: state.update(stage=stage, **values)
        return progress

    def response(self, brief):
        return {"files": [{"path": path, "content": "<p>Original</p>"} for path in brief["generation_batch"]["paths"]], "delete": [], "media": []}

    def test_invalid_batch_styles_and_missing_stylesheets_are_retained_for_the_unified_checks(self):
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            briefs.append(brief)
            response = self.response(brief)
            if len(briefs) == 1:
                response["files"][0]["content"] = '<link rel="stylesheet" href="home.css"><link rel="stylesheet" href="responsive.css">'
                response["files"].append({"path": "home.css", "content": "a{color:red}}"})
            return response

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([brief["generation_batch"]["start"] for brief in briefs], [0, generation_batch_size])
        self.assertEqual(self.workspace.files()["home.css"], b"a{color:red}}")
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size + 1)
        self.assertTrue(all("validation_feedback" not in brief for brief in briefs))
        with self.assertRaises(SiteValidationError):
            check_media_references(self.workspace)

    def test_unclosed_css_does_not_start_a_repair_loop_during_implementation(self):
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            briefs.append(brief)
            response = self.response(brief)
            response["files"].append({"path": "home.css", "content": "a { color: red;"})
            return response

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([brief["generation_batch"]["start"] for brief in briefs], [0, generation_batch_size])
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size + 1)
        self.assertEqual(self.workspace.files()["home.css"], b"a { color: red;")
        self.assertNotIn("generation_feedback", progress.state)

    def test_only_approved_pending_image_downloads_can_wait_and_the_final_media_check_still_requires_actual_files(self):
        progress = self.progress()
        url = "https://own.invalid/photo.png"
        progress.state["source"]["pages"][0]["media"] = [{"url": url}]

        def generate(current, workspace, brief, feedback):
            response = self.response(brief)
            if brief["generation_batch"]["start"] == 0:
                response["files"][0]["content"] = '<img src="assets/photo.png">'
                response["media"] = [{"path": "assets/photo.png", "url": url}]
            return response

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual(progress.state["media_plan"], [{"path": "assets/photo.png", "url": url}])
        with self.assertRaises(SiteValidationError) as error:
            check_media_references(self.workspace)
        self.assertEqual(error.exception.feedback["issues"][0]["target"], "assets/photo.png")
        self.write("index.html", b'<img src="https://foreign.invalid/photo.png">')
        with self.assertRaises(SiteValidationError) as error:
            check_media_references(self.workspace, pending_media={"assets/photo.png"})
        self.assertEqual(error.exception.feedback["issues"][0]["code"], "media-must-be-local")
