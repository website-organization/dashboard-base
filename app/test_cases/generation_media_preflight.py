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

    def test_invalid_batch_styles_and_missing_stylesheets_are_repaired_before_the_next_original_page_advances(self):
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            briefs.append(brief)
            response = self.response(brief)
            if len(briefs) <= 3:
                self.assertEqual(progress.state.get("generation_next_page", 0), 0)
                response["files"][0]["content"] = '<link rel="stylesheet" href="home.css"><link rel="stylesheet" href="responsive.css">'
                response["files"].append({"path": "home.css", "content": "a{color:red}}" if len(briefs) == 1 else "a{color:red}"})
                if len(briefs) == 3:
                    response["files"].append({"path": "responsive.css", "content": "a{max-width:100%}"})
            return response

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual(len(briefs), 4)
        self.assertIn("css-syntax", [issue["code"] for issue in briefs[1]["validation_feedback"]["issues"]])
        self.assertIn({"path": "index.html", "code": "local-media-missing", "target": "responsive.css"}, briefs[2]["validation_feedback"]["issues"])
        self.assertEqual([brief["generation_batch"]["start"] for brief in briefs], [0, 0, 0, generation_batch_size])
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size + 1)
        self.assertEqual(progress.state["repair_round"], 0)

    def test_unclosed_css_is_repaired_in_its_own_batch_before_other_pages_copy_the_broken_design(self):
        progress, briefs = self.progress(), []

        def generate(current, workspace, brief, feedback):
            briefs.append(brief)
            response = self.response(brief)
            if len(briefs) < 3:
                self.assertEqual(progress.state.get("generation_next_page", 0), 0)
                response["files"].append({"path": "home.css", "content": "a { color: red;" + ("}" if len(briefs) == 2 else "")})
            return response

        with patch("app.generation_batches.requested_changes", side_effect=generate):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual([brief["generation_batch"]["start"] for brief in briefs], [0, 0, generation_batch_size])
        self.assertEqual(briefs[1]["validation_feedback"]["issues"][0]["path"], "home.css")
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size + 1)

    def test_persistently_unclosed_css_exhausts_existing_budget_without_advancing_or_gaining_more_attempts(self):
        progress = self.progress()

        def generate(current, workspace, brief, feedback):
            response = self.response(brief)
            response["files"].append({"path": "home.css", "content": "a { color: red;"})
            return response

        with patch("app.generation_batches.requested_changes", side_effect=generate) as generator, self.assertRaises(SiteValidationError):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual(generator.call_count, 3)
        self.assertEqual(progress.state.get("generation_next_page", 0), 0)
        self.assertEqual((progress.state["generation_repair_round"], progress.state["repair_round"]), (2, 2))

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
