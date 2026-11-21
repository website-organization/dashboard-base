from copy import deepcopy
from unittest import TestCase

from app.source_function_inventory import inventory_digest
from app.source_information_scope import source_information_scope
from app.source_media_scope import source_media_scope


class SourceMediaScopeCases(TestCase):
    def test_smaller_original_mobile_placement_limits_the_preview_even_if_the_desktop_image_is_larger(self):
        url = "https://example.org/diagram.jpg"
        original = {"url": "https://example.org/product", "media": [{"url": url, "kind": "img"}]}
        source = {"pages": [original]}
        digest = "b" * 64
        receipt = {
            "policy": 1,
            "source_sha256": inventory_digest(source),
            "catalogue_sha256": "c" * 64,
            "content_sha256": digest,
            "placements": [
                {"page": 0, "viewport": 1440, "width": 890, "height": 590},
                {"page": 0, "viewport": 390, "width": 340, "height": 226},
                {"page": 0, "viewport": 390, "state": "lightbox", "width": 1200, "height": 800},
            ],
        }
        image = {"url": url, "sha256": digest, "quality": "ORIGINAL_SIZE", "original_display": receipt}
        review = {"source": source, "original_catalogue": {"sha256": receipt["catalogue_sha256"]}, "media_library": [image]}
        self.assertEqual(
            source_media_scope(review, original),
            [{"sha256": digest, "native_width": 890, "native_height": 590, "viewport_limits": {"390": [340, 226]}}],
        )

    def test_original_media_requires_prepared_visible_content_with_exact_image_identity_and_native_pixel_bounds(self):
        url = "https://example.org/original.png"
        original = {"media": [{"kind": "img", "url": url}]}
        entry = {
            "url": "https://example.org/large.png",
            "source_urls": [url],
            "sha256": "a" * 64,
            "width": 120,
            "height": 80,
            "quality": "NATIVE_SIZE",
        }
        review = {"media_library": [entry]}
        self.assertEqual(source_media_scope(review, original), [{"sha256": "a" * 64, "native_width": 120, "native_height": 80}])
        for change in ["missing", "hash", "width", "foreign"]:
            value = deepcopy(review)
            if change == "missing":
                value["media_library"] = []
            elif change == "hash":
                value["media_library"][0]["sha256"] = "invalid"
            elif change == "width":
                value["media_library"][0]["width"] = None
            else:
                value["media_library"][0]["source_urls"] = []
            with self.subTest(change=change), self.assertRaises(ValueError):
                source_media_scope(value, original)
        original["media"][0]["initially_hidden"] = True
        self.assertEqual(source_media_scope({}, original), [])

    def test_visible_text_graphics_require_all_independent_facts_and_panorama_content_keeps_its_separate_interaction_contract(self):
        url = "https://example.org/contact.png"
        original = {"text": ["Original heading"], "media": [{"kind": "img", "url": url}]}
        facts = {"kind": "TEXT_GRAPHIC", "texts": ["Original contact", "0123 456"], "uncertain": False}
        review = {
            "source": {"pages": [original]},
            "response": {"files": [{"path": "index.html", "content": "<p>Own page</p>"}]},
            "media_library": [{"url": url, "source_information": facts}],
        }
        result = source_information_scope(review, {"path": "index.html", "source_page": 0})
        self.assertEqual(result["texts"], ["Original heading", "Original contact", "0123 456"])
        self.assertEqual(result["media"], [])
        facts["uncertain"] = True
        with self.assertRaises(ValueError):
            source_information_scope(review, {"path": "index.html", "source_page": 0})
        original["media"][0]["kind"] = "panorama-content"
        self.assertEqual(source_information_scope(review, {"path": "index.html", "source_page": 0})["texts"], ["Original heading"])
