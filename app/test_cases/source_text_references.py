import html
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase

from app.agent_files import AgentFileError, AgentFileLimitError
from app.agent_protocol import parse_response
from app.generation_scope import batch_context, pending_generation, retryable_generation_failure
from app.source_document import SourceDocument
from app.source_link_cleanup import OriginalLinkCleanup
from app.source_preservation import check_source_preservation
from app.source_text_references import source_text_hints, source_text_lines


class SourceTextReferenceCases(TestCase):
    def test_precomputed_text_sections_expand_within_file_limits_and_preserve_all_reachable_original_paragraphs(self):
        parser = SourceDocument("https://own.example.invalid/")
        paragraphs = [f"Absatz {index}: " + "Eigenes <Original> & Wörter " * 14 for index in range(70)]
        parser.feed('<html lang="de"><body>' + "".join("<p>" + html.escape(value) + "</p>" for value in paragraphs) + "</body></html>")
        parser.close()
        page = parser.document()
        page["aliases"] = [page["url"]]
        source = {"source_url": page["url"], "pages": [page]}
        hints = source_text_hints(page, 0)
        state = {"source": source, "generation_strategy": "SOURCE_REFERENCES", "text_section_policy": 1}
        required = batch_context(state)["paths"]
        self.assertGreater(len(required), 1)
        self.assertEqual(required, [section["path"] for section in hints["text_sections"]])
        state["validation_error"] = {"step": "agent-output", "issues": [], "generation_batch": batch_context(state)}
        self.assertTrue(retryable_generation_failure(state))
        self.assertEqual(batch_context({key: value for key, value in state.items() if key != "text_section_policy"})["paths"], ["index.html"])
        pages = {}
        for section in hints["text_sections"]:
            self.assertLessEqual(section["expanded_lines"], 90)
            lines = ['<!doctype html><html lang="de"><head>', '<meta name="viewport" content="width=device-width,initial-scale=1">']
            lines.append("</head><body><main>")
            lines.extend("<p>{{text:0:" + str(index) + "}}</p>" for index in range(section["start"], section["end"]))
            lines.extend('<a href="' + path + '">Abschnitt</a>' for path in required)
            pages[section["path"]] = [*lines, "</main></body></html>"]
        response = {"pages": pages, "files": [], "delete": [], "media": [], "templates": []}
        parsed = parse_response(response, "own-site", pages=required, source=source, routes={page["url"]: "index.html"})
        files = {entry["path"]: entry["content"].encode() for entry in parsed["files"]}
        self.assertTrue(all(len(content.decode().splitlines()) <= 150 for content in files.values()))
        self.assertEqual(check_source_preservation(SimpleNamespace(files=lambda: files), source)["original_text"], "PASSED")
        self.assertEqual(page["text"], [value.rstrip() for value in paragraphs])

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
        for opening in [
            '<p id="doctor">',
            '<p class="doctor-name">',
            '<h2 class="heading" id="own">',
            '<strong aria-current="page">',
            '<span aria-current="page">',
            '<h1 id="skipNavigation7" tabindex="-1">',
            '<span tabindex="0">',
        ]:
            closing = "</" + opening[1:].split()[0] + ">"
            wrapped = self.response(opening + "{{text:0:0}}" + closing)
            content = parse_response(wrapped, "own-site", pages=["index.html"], source=source, routes=routes)["files"][0]["content"]
            self.assertIn(opening + "\n" + html.escape(source["pages"][0]["text"][0]) + "\n" + closing, content)
        nested = self.response("<p><strong>{{text:0:0}}</strong></p>")
        content = parse_response(nested, "own-site", pages=["index.html"], source=source, routes=routes)["files"][0]["content"]
        self.assertIn("<p><strong>\n" + html.escape(source["pages"][0]["text"][0]) + "\n</strong></p>", content)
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
        markers = ["{{text:1:0}}", "{{text:0:99999}}", "prefix {{text:0:0}}", "{{text:999:0}}", "<script>{{text:0:0}}</script>"]
        markers.append('<p title="{{text:0:0}}">Eigener Inhalt</p>')
        markers.extend(['<span aria-hidden="true">{{text:0:0}}</span>', '<span aria-current="unknown">{{text:0:0}}</span>'])
        markers.extend(['<span tabindex="1">{{text:0:0}}</span>', '<span tabindex="-2">{{text:0:0}}</span>'])
        markers.extend(['<p><span aria-hidden="true">{{text:0:0}}</span></p>', "<p><strong>{{text:0:0}}</em></p>"])
        for marker in markers:
            with self.subTest(marker=marker), self.assertRaises(AgentFileError):
                parse_response(self.response(marker), "own-site", pages=["index.html"], source=source, routes=routes)
        with self.assertRaises(AgentFileError):
            parse_response(self.response(), "own-site", pages=["index.html"])
        with self.assertRaises(AgentFileError):
            parse_response(self.response(path="unrelated.html"), "own-site", pages=["unrelated.html"], source=source, routes=routes)
        source["pages"][0]["text"][0] = "Longoriginalword " * 2000
        with self.assertRaises(AgentFileLimitError) as oversized:
            parse_response(self.response(), "own-site", pages=["index.html"], source=source, routes=routes)
        self.assertEqual(oversized.exception.actual["lines"], len(source_text_lines(source["pages"][0]["text"][0])) + 4)
        lines = source_text_lines("Eigene längere Inhalte " * 20)
        self.assertLessEqual(max(map(len, lines)), 130)

    def test_new_initial_strategy_batches_small_sites_without_reinterpreting_old_saved_builds(self):
        source, _ = self.fixture()
        state = {"source": source}
        self.assertFalse(pending_generation(state))
        self.assertTrue(pending_generation({**state, "generation_strategy": "SOURCE_REFERENCES"}))
        self.assertFalse(pending_generation({**state, "generation_strategy": "SOURCE_REFERENCES", "generation_next_page": 2}))
