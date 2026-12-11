from unittest import TestCase

from app.website_mapping_media import archived_image_aliases, image_source_urls, validate_media_assignment
from app.website_media_orders import mapping_media_orders


class MappingImageAliasCases(TestCase):
    def test_archived_identical_image_is_available_to_prompt_and_validation(self):
        rendered = "https://example.invalid/.room.jpg/picture-1200"
        original = "https://example.invalid/room.jpg"
        source = {"pages": [{"url": "https://example.invalid/", "media": [{"kind": "img", "url": rendered}, {"kind": "img", "url": original}]}]}
        item = {"id": "room", "kind": "MEDIA", "source": {"url": rendered}, "origins": [{"page": 0}]}
        catalogue = {
            "items": [
                {"kind": "ARCHIVED_RESPONSE", "source": {"url": rendered, "sha256": "a" * 64}},
                {"kind": "ARCHIVED_RESPONSE", "source": {"url": original, "sha256": "a" * 64}},
            ]
        }
        aliases = archived_image_aliases(catalogue)
        self.assertEqual(set(image_source_urls(item, source, aliases)), {rendered, original})
        element = {"id": "room", "execution_target": "MEDIA_PREPARATION", "media_work": {"source_url": original}}
        validate_media_assignment(element, item, source, aliases)
        element.update(treatment="IMPROVE", placements=[])
        element["media_work"].update(action="ENHANCE", instruction="Schärfen", expected_result="Scharfes Raumfoto")
        archived = [{"id": f"archive-{index}", **entry} for index, entry in enumerate(catalogue["items"])]
        orders = mapping_media_orders(source, {"items": [item, *archived]}, [element])
        self.assertEqual(orders[0]["source_urls"], [original])
        for digest in ("b" * 64, None):
            catalogue["items"][1]["source"]["sha256"] = digest
            aliases = archived_image_aliases(catalogue)
            with self.assertRaisesRegex(ValueError, "image_source_urls"):
                validate_media_assignment(element, item, source, aliases)
        self.assertEqual(image_source_urls(item, source), [rendered])

    def test_relative_source_keeps_scope_and_excludes_unlisted_images(self):
        rendered = "https://example.invalid/image.jpg"
        redirect = "https://example.invalid/redirect.jpg"
        other = "https://example.invalid/other.jpg"
        source = {"pages": [{"url": "https://example.invalid/page", "media": [{"kind": "img", "url": rendered}, {"kind": "img", "url": other}]}]}
        item = {"kind": "ELEMENT", "source": {"attributes": {"src": "/image.jpg"}}, "origins": [{"page": 0}]}
        catalogue = {
            "items": [
                {"kind": "ARCHIVED_RESPONSE", "source": {"url": redirect, "final_url": rendered, "sha256": "a" * 64}},
                {"kind": "ARCHIVED_RESPONSE", "source": {"url": other, "sha256": "b" * 64}},
            ]
        }
        self.assertEqual(image_source_urls(item, source, archived_image_aliases(catalogue)), [rendered])
