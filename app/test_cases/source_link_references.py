from copy import deepcopy
from unittest import TestCase

from app.agent_files import AgentFileError, AgentFileLimitError
from app.source_document import SourceDocument
from app.source_text_references import expand_source_text


class SourceLinkReferenceCases(TestCase):
    def fixture(self):
        page = {"url": "https://own.example.invalid/", "text": ["Originale Berufsordnung & Kontakt"], "compact_text_wrappers": True}
        source = {"pages": [page]}
        address = "https://original.example.invalid/rechtliches/berufsordnung.html"
        opening = '<a href="' + address + '" target="_blank" rel="noopener" download="Recht.pdf">'
        return source, address, opening

    def expand(self, source, content):
        return expand_source_text(
            {"files": [{"path": "index.html", "content": content}], "delete": []}, source, {source["pages"][0]["url"]: "index.html"}
        )["files"][0]["content"]

    def test_long_original_link_attributes_expand_without_losing_text_targets_or_file_limits(self):
        source, address, opening = self.fixture()
        original = deepcopy(source)
        marker = opening + "{{text:0:0}}</a>"
        self.assertLessEqual(len(marker), 150)
        content = self.expand(source, marker)
        self.assertEqual(len(content.splitlines()), 3)
        self.assertTrue(all(len(line) <= 150 for line in content.splitlines()))
        parser = SourceDocument(source["pages"][0]["url"])
        parser.feed(content)
        parser.close()
        self.assertEqual(parser.document()["links"], [{"url": address, "text": source["pages"][0]["text"][0], "absolute": True}])
        self.assertIn('download="Recht.pdf"', content)
        self.assertIn('target="_blank" rel="noopener"', content)
        self.assertEqual(source, original)
        with self.assertRaises(AgentFileLimitError) as failure:
            self.expand(source, "<p>Füllzeile</p>\n" * 149 + marker)
        self.assertEqual(failure.exception.actual["lines"], 152)
        with self.assertRaises(AgentFileLimitError):
            self.expand(source, '<a href="https://original.example.invalid/' + "x" * 150 + '">{{text:0:0}}</a>')

    def test_extended_link_references_still_reject_events_hidden_text_and_unsupported_attributes(self):
        source, address, _ = self.fixture()
        for attributes in ['onclick="run()"', 'style="display:none"', 'aria-hidden="true"', 'target="_other"', 'rel="script"']:
            with self.subTest(attributes=attributes), self.assertRaises(AgentFileError):
                self.expand(source, '<a href="' + address + '" ' + attributes + ">{{text:0:0}}</a>")
        with self.assertRaises(AgentFileError):
            self.expand(source, '<p class="' + "x" * 70 + '">{{text:0:0}}</p>')
