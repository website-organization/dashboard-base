from unittest import TestCase

from app.original_catalogue_items import OriginalCatalogue
from app.rebuild_source_projection import apply_original_projection, native_original_projection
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

    def test_catalogue_preserves_raw_href_and_projection_uses_full_download_url_without_duplicate_controls(self):
        href = "MT16.pdf"
        target = "https://original.example.invalid/files/" + href
        anchor = {"tag": "a", "attributes": {"href": href}, "text": "365 kB"}
        page = {"url": "https://original.example.invalid/downloads", "text": [], "links": [], "media": [], "interactive_elements": []}
        link = {"url": target, "text": anchor["text"]}
        document = {"title": "", "language": "de", "texts": [], "links": [link], "controls": [anchor], "media": [], "frames": []}
        catalogue = OriginalCatalogue()
        for width in [1440, 390]:
            catalogue.rendered_view(0, width, document)
        item = next(i for i in catalogue.result()["items"] if i["kind"] == "RENDERED_CONTROL")
        self.assertEqual((item["source"]["original_href"], item["source"]["attributes"]["href"]), (href, target))
        self.assertEqual(anchor["attributes"]["href"], href)
        for original_controls in [[], [{"tag": "a", "parent": None, "text": anchor["text"], "attributes": {"href": target}}]]:
            source = {"pages": [{**page, "interactive_elements": original_controls}]}
            projection = native_original_projection(source, catalogue.result())
            controls = apply_original_projection(source, projection)["pages"][0]["interactive_elements"]
            self.assertEqual([c["attributes"]["href"] for c in controls], [target])
