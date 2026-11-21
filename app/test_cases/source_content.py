from copy import deepcopy
from unittest import TestCase

from app.source_content import describe_source_content
from app.test_cases.source_fixtures import source_page


class SourceContentCases(TestCase):
    def pages(self):
        return [source_page('<html lang="de"><p>Gemeinsame Navigation</p></html>', f"https://own.example.invalid/{index}") for index in range(5)]

    def test_navigation_only_and_short_headings_are_described_without_mutating_source(self):
        pages = self.pages()
        for index, page in enumerate(pages[:3]):
            page["text"].append(f"Eigener ausführlicher Seiteninhalt mit mindestens vierzig Zeichen Nummer {index}")
        for index, page in enumerate(pages):
            page["interactive_elements"] = [{"tag": "body", "attributes": {"onload": f"layout({index})"}, "text": str(index)}]
            page["scripts"] = [{"url": None, "text": f"pageId={index}", "external": False}]
        pages[4]["text"].append("Aktuelles")
        source = {"pages": pages}
        original = deepcopy(source)
        result = describe_source_content(source)
        self.assertEqual([page.get("content_state") for page in result["pages"]], [None, None, None, "NAVIGATION_ONLY", "SPARSE"])
        self.assertEqual(source, original)

    def test_forms_downloads_unique_images_and_interactive_functions_are_not_empty_pages(self):
        pages = self.pages()
        for page in pages:
            page["links"].append({"url": "https://own.example.invalid/shared-catalogue.pdf"})
        pages[0]["forms"] = [{"action": "https://own.example.invalid/send"}]
        pages[1]["media"] = [{"url": "https://own.example.invalid/photo.png"}]
        pages[2]["links"] = [{"url": "https://own.example.invalid/download.pdf?version=2"}]
        pages[3]["interactive_elements"] = [{"tag": "button", "id": "own-calculator"}]
        result = describe_source_content({"pages": pages})
        self.assertEqual([page.get("content_state") for page in result["pages"]], [None, None, None, None, "NAVIGATION_ONLY"])
        pages[4]["panoramas"] = [{"initial": "own-original-scene", "scenes": [{"url": "own-original-scene"}]}]
        result = describe_source_content({"pages": pages})
        self.assertTrue(all("content_state" not in page for page in result["pages"]))

    def test_languages_are_compared_separately_and_small_sources_are_not_guessed(self):
        pages = self.pages()
        for page in pages[2:]:
            page["language"] = "en"
        source = {"pages": pages}
        self.assertEqual(describe_source_content(source), source)

    def test_short_pages_with_distinct_visitor_actions_retain_their_content(self):
        source = describe_source_content({"pages": self.pages()})
        pages = source["pages"]
        pages[0]["links"].append({"url": "https://own.example.invalid/book", "text": "Termin"})
        pages[1]["catalog_states"] = [{"label": "Regler"}]
        for page, tag in zip(pages[2:], ["iframe", "embed", "object"], strict=True):
            page["interactive_elements"] = [{"tag": tag, "attributes": {"data" if tag == "object" else "src": "/viewer"}}]
        result = describe_source_content(source)
        self.assertTrue(all("content_state" not in page for page in result["pages"]))
        self.assertTrue(all(page["content_state"] == "NAVIGATION_ONLY" for page in pages))
