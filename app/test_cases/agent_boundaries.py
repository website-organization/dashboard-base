import unittest
from copy import deepcopy

from app.agent_clarification import AgentClarification
from app.agent_files import AgentFileError, AgentFileLimitError, change_set, scoped_changes, website_path, website_slug, website_text
from app.agent_protocol import parse_response, response_schema
from app.website_limits import maximum_website_files


class AgentBoundaryCases(unittest.TestCase):
    def test_generation_requires_every_scoped_html_page_and_preserves_additional_files(self):
        paths = ["index.html", "pages/page-2.html"]
        response = {"files": [{"path": "assets/main.css", "content": "body { color: blue; }"}], "delete": [], "media": []}
        contents = {path: f"<p>{path}</p>" for path in paths}
        for pages in [None, {}, {"index.html": "<p>Start</p>"}, {**contents, paths[1]: " "}, {**contents, "other.html": "<p>Fremd</p>"}]:
            body = response if pages is None else {**response, "pages": pages}
            with self.subTest(pages=pages), self.assertRaises(AgentFileError):
                parse_response(body, "own-site", pages=paths)
        body = {**response, "pages": contents}
        original = deepcopy(body)
        parsed = parse_response(body, "own-site", pages=paths)
        files, deleted = change_set({key: value for key, value in parsed.items() if key != "media"})
        self.assertEqual(set(files), {*paths, "assets/main.css"})
        self.assertEqual(files[paths[1]], contents[paths[1]].encode())
        self.assertEqual(deleted, set())
        self.assertEqual(body, original)
        self.assertEqual(response_schema(pages=paths)["properties"]["pages"]["required"], paths)

    def test_slug_format_and_length(self):
        for value in ["site", "site-1", "a" * 80]:
            with self.subTest(value=value):
                self.assertEqual(website_slug(value), value)
        for value in [None, 1, "", "a" * 81, "-a", "a-", "a--b", "../a", "A", "a\n", "a_b"]:
            with self.subTest(value=value), self.assertRaises(AgentFileError):
                website_slug(value)

    def test_paths_cannot_escape_or_change_tooling(self):
        for value in ["../index.html", "/index.html", "a/../index.html", "a\\index.html", "all_websites/other/index.html", "DIST/x.html"]:
            with self.subTest(value=value), self.assertRaises(AgentFileError):
                website_path(value)
        for value in ["package.json", "package-lock.json", "vite.config.ts", "tsconfig.app.json", "x.js", "node_modules/x.ts", ".hidden.txt"]:
            with self.subTest(value=value), self.assertRaises(AgentFileError):
                website_path(value)
        for value in ["index.html", "sub/style.css", "x.tsx", "info.json", "icons/logo.svg"]:
            with self.subTest(value=value):
                self.assertEqual(website_path(value), value)
        self.assertEqual(website_path("media/Video.MP4", media=True), "media/Video.MP4")
        with self.assertRaises(AgentFileError):
            website_path("media/video.mp4")

    def test_text_line_character_and_utf8_boundaries(self):
        for value in ["", "äöü", "a" * 150, "\n".join("a" for _ in range(150))]:
            with self.subTest(value=value):
                self.assertEqual(website_text(value), value.encode())
        for value in ["a" * 151, "\n".join("a" for _ in range(151))]:
            with self.subTest(length=len(value)), self.assertRaises(AgentFileLimitError):
                website_text(value)
        for value in [None, 1, "\x00", "\ud800"]:
            with self.subTest(value=value), self.assertRaises(AgentFileError):
                website_text(value)

    def test_change_conflicts_and_count_limits(self):
        entry = {"path": "x.html", "content": "a"}
        for body in [
            {"files": [entry, entry], "delete": []},
            {"files": [entry], "delete": ["x.html"]},
            {"files": [], "delete": ["x.html", "x.html"]},
            {"files": [], "delete": ["index.html"]},
            {"files": [{**entry, "extra": True}], "delete": []},
            {"files": [], "delete": [], "extra": True},
            {"files": None, "delete": []},
            {"files": [], "delete": [f"x{i}.html" for i in range(maximum_website_files + 1)]},
        ]:
            with self.subTest(body=body), self.assertRaises(AgentFileError):
                change_set(body)
        files, deleted = change_set({"files": [entry], "delete": [f"x{i}.html" for i in range(maximum_website_files - 1)]})
        self.assertEqual(files, {"x.html": b"a"})
        self.assertEqual(len(deleted), maximum_website_files - 1)

    def test_scope_and_input_immutability(self):
        body = {"files": [{"path": "all_websites/own-site/index.html", "content": "Hallo"}], "delete": [], "media": []}
        original = deepcopy(body)
        result = scoped_changes(body, "own-site")
        self.assertEqual(result["files"], [{"path": "index.html", "content": "Hallo"}])
        self.assertEqual(body, original)
        for path in ["all_websites/other-site/index.html", "../other-site/index.html"]:
            with self.subTest(path=path), self.assertRaises(AgentFileError):
                scoped_changes({**body, "files": [{"path": path, "content": "Hallo"}]}, "own-site")

    def test_portal_question_cannot_include_mutations(self):
        response = {"files": [], "delete": [], "media": [], "question": " Welche Farbe? "}
        with self.assertRaises(AgentClarification) as clarification:
            parse_response(response, "own-site", portal=True)
        self.assertEqual(clarification.exception.question, "Welche Farbe?")
        for change in [{"question": " "}, {"question": "x" * 301}, {"question": "a\nb"}, {"files": [{"path": "index.html", "content": "x"}]}]:
            with self.subTest(change=change), self.assertRaises(AgentFileError):
                parse_response({**response, **change}, "own-site", portal=True)
        self.assertEqual(parse_response({**response, "question": None}, "own-site", portal=True), {"files": [], "delete": [], "media": []})
        self.assertNotIn("question", response_schema()["properties"])
        self.assertIn("question", response_schema(True)["required"])
