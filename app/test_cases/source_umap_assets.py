import copy
import json
from unittest import TestCase
from unittest.mock import patch

from app.original_catalogue_items import OriginalCatalogue
from app.rebuild_original_positions import original_capability_references
from app.source_download_urls import source_download_urls
from app.source_function_inventory import source_function_inventory
from app.source_http import SourceUnavailable
from app.source_image_urls import source_image_urls
from app.source_media_scope import visible_source_media
from app.source_resource_inventory import original_resource_index
from app.source_umap_assets import popup_references
from app.source_umap_contract import missing_umap_maps, umap_records_valid
from integration.umap_fixture import collect_umap_fixture, layer_url, umap_documents


class SourceUmapAssetCases(TestCase):
    def setUp(self):
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)

    def source(self, description):
        documents = umap_documents()
        layer = json.loads(documents[layer_url])
        properties = layer["features"][0]["properties"]
        properties.update(description=description, image="https://assets.example.invalid/variable.png")
        properties["_umap_options"] = {"iconUrl": "/uploads/icon.svg"}
        documents[layer_url] = json.dumps(layer).encode()
        return collect_umap_fixture(documents)[0]

    def test_original_map_popup_media_links_downloads_and_frames_enter_their_own_complete_source_inventory(self):
        description = (
            "{{{image}}} [[https://agency.example.invalid/|{{https://assets.example.invalid/photo.jpg|400}}]] "
            '[[https://assets.example.invalid/information.pdf|PDF]] <img src="https://assets.example.invalid/html.png"> '
            '<a href="mailto:original@example.invalid">Mail</a> {{{https://video.example.invalid/embed/123|315*560}}}'
        )
        source = self.source(description)
        page = source["pages"][0]
        self.assertTrue(umap_records_valid(page))
        assets = page["embedded_map_assets"]
        media = {entry["url"] for entry in assets if entry["kind"] == "MEDIA"}
        self.assertTrue({"https://assets.example.invalid/variable.png", "https://assets.example.invalid/photo.jpg"} <= media)
        self.assertTrue(media <= set(source_image_urls(source, variants=False)))
        self.assertFalse(media & visible_source_media(page))
        self.assertEqual(source_download_urls(source), ["https://assets.example.invalid/information.pdf"])
        self.assertTrue(any(entry["url"].startswith("mailto:") for entry in assets))
        index = {entry["url"]: entry for entry in original_resource_index(source)}
        self.assertTrue(media <= set(index))
        self.assertIn("https://video.example.invalid/embed/123", index)
        self.assertNotIn("mailto:original@example.invalid", index)
        self.assertTrue(all("map_asset" in index[url]["references"]["0"] for url in media))
        catalogue = OriginalCatalogue()
        catalogue.source_page(page, 0)
        self.assertEqual(sum(item["kind"] == "MAP_ASSET" for item in catalogue.result()["items"]), len(assets))
        capability = next(entry for entry in source_function_inventory(source)["pages"][0]["capabilities"] if entry["source"].get("original_map"))
        linked = original_capability_references(capability, catalogue.result()["items"], page)
        identifiers = {item["id"] for item in catalogue.result()["items"] if item["kind"] == "MAP_ASSET"}
        self.assertTrue(identifiers <= set(linked["original_positions"]))
        self.assertFalse(source_function_inventory(source)["capture_complete"])
        self.assertTrue(any(entry["url"] == "https://video.example.invalid/embed/123" for entry in missing_umap_maps(source)))

    def test_missing_popup_assets_or_unsafe_addresses_cannot_be_accepted_as_a_complete_original_map(self):
        with self.assertRaises(ValueError):
            popup_references("{large}" * 100, "https://map.example.invalid/", {"large": "x" * 2000})
        source = self.source("{{https://assets.example.invalid/photo.jpg}}")
        self.assertTrue(source_function_inventory(source)["capture_complete"])
        absent = copy.deepcopy(source["pages"][0])
        absent.pop("embedded_map_assets")
        self.assertFalse(umap_records_valid(absent))
        absent = copy.deepcopy(source["pages"][0])
        absent["media"] = [entry for entry in absent["media"] if entry["kind"] != "map-popup"]
        self.assertFalse(umap_records_valid(absent))
        for address in ["javascript:alert(1)", "https://user:password@assets.example.invalid/photo.jpg"]:
            with self.subTest(address=address), self.assertRaises(SourceUnavailable):
                self.source("{{" + address + "}}")
        self.assertEqual(
            popup_references('<img src="https://assets.example.invalid/photo.jpg">', "https://map.example.invalid/", {}),
            [{"kind": "MEDIA", "url": "https://assets.example.invalid/photo.jpg"}],
        )
