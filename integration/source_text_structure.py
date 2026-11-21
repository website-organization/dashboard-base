import hashlib
from unittest import TestCase

from app.source_document import SourceDocument
from app.source_text_references import source_text_sections
from app.source_text_structure_storage import original_text_structure, source_text_groups


class SourceTextStructureCases(TestCase):
    def fixture(self):
        content = (
            "<p>Vorheriger Absatz.</p><p>14. Eine ausführliche Überschrift</p><p>&nbsp;&nbsp;Die Gründe sind:</p>"
            "<p>&nbsp;&nbsp;&nbsp;&nbsp;Erster vollständiger Grund.</p>"
            "<p>&nbsp;&nbsp;&nbsp;&nbsp;Zweiter vollständiger Grund.</p><p>&nbsp;&nbsp;Weiterer Absatz.</p>"
        ).encode()
        parser = SourceDocument("https://own.example.invalid/")
        parser.feed(content.decode())
        page = {**parser.document(), "document_sha256": hashlib.sha256(content).hexdigest()}
        return page, content

    def test_archived_paragraph_indentation_binds_complete_sentence_lists_to_their_heading_and_intro(self):
        page, content = self.fixture()
        record = original_text_structure(page, "text/html;charset=utf-8", content)
        review = {"source_text_structure": {page["url"]: record}}
        groups = source_text_groups(review, page)
        self.assertIn([1, 5], groups)
        sections = source_text_sections(page, 0, compact_wrappers=True, maximum_text_lines=4, text_groups=groups)
        self.assertEqual([(value["start"], value["end"]) for value in sections], [(0, 1), (1, 5), (5, 6)])
        self.assertTrue(all(value["expanded_lines"] <= 4 for value in sections))
        with self.assertRaises(ValueError):
            original_text_structure(page, "text/html", content + b"changed")
        self.assertEqual(source_text_groups(review, {**page, "text": [*page["text"], "new"]}), [])
        review["source"] = {"pages": [page]}
        projected = {**page, "text": [*page["text"], "Browser-only text"]}
        self.assertEqual(source_text_groups(review, projected), groups)
        self.assertEqual(source_text_groups(review, {**page, "text": ["changed", *page["text"][1:]]}), [])
        record["groups"].append([len(page["text"]), len(projected["text"])])
        with self.assertRaises(ValueError):
            source_text_groups(review, projected)
        with self.assertRaises(ValueError):
            source_text_groups(review, {**page, "document_sha256": "a" * 64})

    def test_semantic_html_lists_and_long_headings_preserve_all_raw_text_and_unsupported_augments_do_not_guess_positions(self):
        content = b"<h2>Heading</h2><p>Intro</p><ul><li>First.</li><li>Second.</li></ul><p>After</p>"
        parser = SourceDocument("https://own.example.invalid/")
        parser.feed(content.decode())
        page = {**parser.document(), "document_sha256": hashlib.sha256(content).hexdigest()}
        record = original_text_structure(page, "text/html", content)
        self.assertEqual(record["status"], "EXACT_TEXT_POSITIONS")
        self.assertIn([2, 4], record["groups"])
        augmented = original_text_structure({**page, "text": [*page["text"], "runtime"]}, "text/html", content)
        self.assertEqual(augmented["groups"], [])
        self.assertEqual(augmented["status"], "SOURCE_AUGMENTATION_REQUIRES_SEPARATE_GROUPING")
