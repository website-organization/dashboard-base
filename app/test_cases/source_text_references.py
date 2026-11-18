import html
from copy import deepcopy
from unittest import TestCase

from app.agent_files import AgentFileError
from app.agent_protocol import parse_response
from app.generation_scope import pending_generation
from app.source_document import SourceDocument
from app.source_link_cleanup import OriginalLinkCleanup
from app.source_text_references import source_text_hints, source_text_lines


class SourceTextReferenceCases(TestCase):
    def test_unapproved_external_anchors_preserve_visible_content_and_original_targets(self):
        allowed = {"https://original.example.invalid/?one=1&two=2", "mailto:own@example.invalid"}
        content = '<main><a href="https://original.example.invalid/?one=1&amp;two=2">Original</a>\n'
        content += '<a href="mailto:own@example.invalid">E-Mail</a><a href="page-2.html">Lokal</a><a id="own">Anker</a>\n'
        content += '<a href="tel:+491234" title="Klick > Anruf"><strong>1234</strong></a><a href="https://new.example.invalid">Karte</a>\n'
        content += '<a href="https://[invalid">Text &amp; Inhalt</a><a href="https://new.example.invalid" /></main>'
        parser = OriginalLinkCleanup(content, "index.html", allowed)
        parser.feed(content)
        parser.close()
        self.assertEqual(parser.removed_links, 4)
        expected = content[: content.index('<a href="tel:')]
        expected += "<strong>1234</strong>Karte\nText &amp; Inhalt</main>"
        self.assertEqual(parser.result(), expected)
        again = OriginalLinkCleanup(parser.result(), "index.html", allowed)
        again.feed(again.content)
        again.close()
        self.assertEqual(again.result(), expected)
        self.assertEqual(again.removed_links, 0)

    def fixture(self):
        first = {
            "url": "https://own.example.invalid/",
            "text": ['Eigener Absatz <script>alert("x")</script> & weitere Inhalte', "Gemeinsamer Kontakt"],
        }
        second = {"url": "https://own.example.invalid/en", "text": ["Own English paragraph", "Gemeinsamer Kontakt"]}
        source = {"pages": [source_text_hints(first, 0), source_text_hints(second, 1)]}
        routes = {first["url"]: "index.html", second["url"]: "pages/page-2.html"}
        return source, routes

    def response(self, marker="{{text:0:0}}", path="index.html"):
        return {
            "pages": {path: ["{{include:start}}", "<p>", marker, "</p>", "</body></html>"]},
            "files": [],
            "delete": [],
            "media": [],
            "templates": [{"name": "start", "lines": ["<!doctype html><html><head><title>Own</title></head><body>"]}],
        }

    def test_original_text_references_are_escaped_lossless_and_bound_to_their_page(self):
        source, routes = self.fixture()
        original = deepcopy(source)
        response = self.response()
        parsed = parse_response(response, "own-site", pages=["index.html"], source=source, routes=routes)
        content = parsed["files"][0]["content"]
        self.assertIn(html.escape(source["pages"][0]["text"][0]), content)
        self.assertNotIn("<script>", content)
        parser = SourceDocument("https://website.invalid/index.html")
        parser.feed(content)
        parser.close()
        self.assertIn(source["pages"][0]["text"][0], parser.document()["text"])
        self.assertEqual(source, original)
        self.assertEqual(response, self.response())
        section = self.response(path="index-part-2.html")
        self.assertIn(
            "&lt;script&gt;", parse_response(section, "own-site", pages=["index-part-2.html"], source=source, routes=routes)["files"][0]["content"]
        )
        shared = self.response("{{text:1:1}}")
        self.assertIn(
            "Gemeinsamer Kontakt", parse_response(shared, "own-site", pages=["index.html"], source=source, routes=routes)["files"][0]["content"]
        )

    def test_foreign_missing_inline_and_oversized_source_references_cannot_escape_normal_file_limits(self):
        source, routes = self.fixture()
        for marker in ["{{text:1:0}}", "{{text:0:99999}}", "prefix {{text:0:0}}", "{{text:999:0}}"]:
            with self.subTest(marker=marker), self.assertRaises(AgentFileError):
                parse_response(self.response(marker), "own-site", pages=["index.html"], source=source, routes=routes)
        with self.assertRaises(AgentFileError):
            parse_response(self.response(), "own-site", pages=["index.html"])
        with self.assertRaises(AgentFileError):
            parse_response(self.response(path="unrelated.html"), "own-site", pages=["unrelated.html"], source=source, routes=routes)
        source["pages"][0]["text"][0] = "Longoriginalword " * 2000
        with self.assertRaises(AgentFileError):
            parse_response(self.response(), "own-site", pages=["index.html"], source=source, routes=routes)
        lines = source_text_lines("Eigene längere Inhalte " * 20)
        self.assertLessEqual(max(map(len, lines)), 130)

    def test_new_initial_strategy_batches_small_sites_without_reinterpreting_old_saved_builds(self):
        source, _ = self.fixture()
        state = {"source": source}
        self.assertFalse(pending_generation(state))
        self.assertTrue(pending_generation({**state, "generation_strategy": "SOURCE_REFERENCES"}))
        self.assertFalse(pending_generation({**state, "generation_strategy": "SOURCE_REFERENCES", "generation_next_page": 2}))
