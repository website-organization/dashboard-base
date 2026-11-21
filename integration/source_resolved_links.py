from unittest import TestCase

from app.source_audit_reconciliation import reconcile_original_view


class ResolvedOriginalLinkCases(TestCase):
    def test_document_base_resolved_pdf_and_distinct_fragments_keep_occurrences_and_targets(self):
        base = "https://original.example.invalid/files/"
        href = "guide.pdf?lang=de#page=3"
        anchor = {"tag": "a", "attributes": {"href": href}, "text": "Datenblatt"}
        link = {"url": base + href, "text": anchor["text"]}
        page = {
            "url": "https://original.example.invalid/de/downloads",
            "text": [],
            "links": [link],
            "interactive_elements": [{**anchor, "attributes": {"href": base + href}}],
        }
        document = {"title": "", "language": "", "texts": [], "links": [link], "media": [], "controls": [anchor], "frames": []}
        view = {"document": document, "requests": [], "errors": []}
        self.assertEqual(reconcile_original_view(page, view), [])
        for changed in [
            {"links": [{**link, "url": base + "guide.pdf?lang=de#page=4"}]},
            {"links": [{**link, "text": "Andere Position"}]},
            {"links": [link, link], "controls": [anchor, anchor]},
        ]:
            with self.subTest(changed=changed):
                findings = reconcile_original_view(page, {**view, "document": {**document, **changed}})
                self.assertEqual([finding["kind"] for finding in findings], ["RENDERED_CONTROL_NOT_CAPTURED"])

    def test_http_origin_with_implicit_root_path_matches_browser_serialization(self):
        control = {"tag": "a", "attributes": {"href": "https://original.example.invalid"}, "text": "Start"}
        link = {"url": "https://original.example.invalid/", "text": "Start"}
        page = {"url": link["url"], "text": [], "links": [link], "interactive_elements": [control]}
        document = {"title": "", "language": "", "texts": [], "links": [link], "media": [], "controls": [control], "frames": []}
        self.assertEqual(reconcile_original_view(page, {"document": document, "requests": [], "errors": []}), [])
