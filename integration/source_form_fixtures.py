import shlex
from copy import deepcopy
from pathlib import Path
from unittest.mock import ANY, patch

from app.test_cases.source_fixtures import source_page, viewport
from app.website_generation import generate_website
from integration.build_fixtures import ActualBuildCase


class SourceFormCase(ActualBuildCase):
    def setUp(self):
        super().setUp()
        recipe = self.seed / "justfile"
        prettier = shlex.quote(str(Path("node_modules/.bin/prettier").resolve()))
        recipe.write_text("set positional-arguments\n\n" + recipe.read_text() + f'\nformat-source *files:\n    {prettier} --write "$@"\n')
        self.commit_seed("Own real formatter for source form repair")
        self.source.before = self.source.git(self.source.remote, "rev-parse", "main")
        self.contents = [
            "<h1>Eigene Startseite</h1>",
            '<h1>Berechnung</h1><form><label>Stunden<input name="hours" type="number" min="1" max="8" value="2" required></label>'
            '<button type="submit">Berechnen</button></form>',
            '<h1>Kontakt</h1><form><label>E-Mail<input name="email" type="email" required></label>'
            '<label>Nachricht<textarea name="message" required></textarea></label><button type="submit">Senden</button></form>',
        ]
        self.original = {
            "pages": [source_page(content, f"https://own-source.example.invalid/page-{index}") for index, content in enumerate(self.contents)],
            "media": [],
        }
        self.briefs = []

    def generate(self, repair):
        def agent(workspace, brief, **options):
            self.assertEqual(workspace.slug, self.customer.slug)
            self.assertIn("binary", options)
            self.briefs.append(deepcopy(brief))
            files = []
            for index, content in enumerate(self.contents):
                path = "index.html" if index == 0 else f"pages/page-{index + 1}.html"
                if repair and len(self.briefs) > 1 and index:
                    content = content.replace("<form>", '<form action="' + self.original["pages"][index]["forms"][0]["action"] + '">')
                document = "<!doctype html><html><head>" + viewport + "</head><body>" + content + "</body></html>"
                files.append({"path": path, "content": document.replace("><", ">\n<")})
            return {"files": files, "delete": []}

        with (
            self.repository(changed=False) as repository,
            patch("app.website_generation.collect_source", return_value=deepcopy(self.original)) as collector,
            patch("app.source_capture_build.store_source_snapshot", return_value={"status": "CAPTURED_NOT_AUDITED"}),
            patch("app.agent_generation.generate_changes", side_effect=agent),
            patch("app.website_generation.prepare_source_function_plans", return_value={}),
        ):
            try:
                generate_website(self.progress, repository, self.directory)
            finally:
                collector.assert_called_once_with(self.progress.brief["source_url"], archive_directory=ANY)

    def assert_feedback(self, feedback):
        changed = [entry for entry in feedback["issues"] if entry["code"] == "original-form-changed"]
        self.assertEqual(
            [(entry["path"], entry["source_page"], entry["form_index"]) for entry in changed],
            [("pages/page-2.html", 1, 0), ("pages/page-3.html", 2, 0)],
        )
        for entry in changed:
            difference = entry["form_difference"]
            self.assertEqual(difference["candidate_form_index"], 0)
            self.assertEqual(difference["form_attributes"], ["action"])
            self.assertEqual(difference["field_changes"], [])
        self.assertEqual(
            [entry["path"] for entry in feedback["issues"] if entry["code"] == "unexpected-form"], ["pages/page-2.html", "pages/page-3.html"]
        )
