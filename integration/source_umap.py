import copy
import json
import time
from html import escape
from unittest.mock import patch

from app.database import database
from app.job_build_progress import step_counts
from app.models import WebsiteBuild, WebsiteSourceResource
from app.original_catalogue_items import OriginalCatalogue
from app.probe_protocol import source_result
from app.source_capture_archive import configure_source_capture
from app.source_content import describe_source_content
from app.source_function_inventory import source_function_inventory
from app.source_generation_instructions import source_generation_instructions
from app.source_http import SourceUnavailable
from app.source_preservation import SourceFunctionUnavailable, check_source_functions
from app.source_resource_inventory import original_resource_index
from app.source_snapshot import store_source_snapshot
from app.source_umap_capture import collect_umap
from app.source_umap_contract import missing_umap_maps, umap_records_valid
from app.source_umap_document import umap_configuration, umap_identity, umap_layer, umap_layer_addresses
from integration.fixtures import approved_customer
from integration.support import IntegrationCase
from integration.umap_fixture import collect_umap_fixture, layer_url, map_url, umap_documents


class SourceUmapCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.archive = self.directory / "original"
        self.archive.mkdir(mode=0o700)
        configure_source_capture(self.archive)
        self.source, self.documents, self.calls = collect_umap_fixture()

    def test_source_crawler_automatically_secures_original_map_layers_and_every_location_with_raw_provenance(self):
        self.assertEqual(self.calls, [map_url, layer_url])
        self.assertTrue(source_result(self.source))
        page = self.source["pages"][0]
        embedded = page["embedded_maps"][0]
        self.assertEqual((embedded["frame_url"], embedded["url"]), (map_url + "#3/50/12", map_url))
        self.assertEqual(embedded["layers"][0]["data"]["features"][0]["properties"]["description"], "Original address, phone and email")
        snapshot = store_source_snapshot(self.build.id, self.source, self.archive)
        self.assertEqual(snapshot["resources"], 3)
        self.assertEqual(database.session.query(WebsiteSourceResource).count(), 3)
        self.assertEqual(database.session.query(WebsiteSourceResource).filter_by(url=layer_url).one().content, self.documents[layer_url])
        index = {entry["url"]: entry for entry in original_resource_index(self.source)}
        self.assertEqual(index[layer_url]["references"], {"0": {"map_layer": [{"map": 0, "layer": 0}]}})
        inventory = source_function_inventory(self.source)
        self.assertTrue(inventory["capture_complete"])
        self.assertTrue(any(entry["source"].get("original_map") == embedded for entry in inventory["pages"][0]["capabilities"]))
        catalogue = OriginalCatalogue()
        catalogue.source_page(page, 0)
        feature = next(item for item in catalogue.result()["items"] if item["kind"] == "MAP_FEATURE")
        self.assertEqual(feature["origins"][0]["path"], ["layers", 0, "features", 0])
        self.assertIn("exakte Original-iframe-URL", source_generation_instructions({"original_website": self.source}))
        self.assertEqual(step_counts({"source": self.source})["original_maps"], (1, 1, "Originalkarten mit 1 Standortobjekten erfasst"))

    def test_changed_or_missing_original_map_content_cannot_be_accepted_as_secured_source(self):
        changed = copy.deepcopy(self.source)
        changed["pages"][0]["embedded_maps"][0]["layers"][0]["data"]["features"][0]["properties"]["name"] = "invented agency"
        with self.assertRaisesRegex(ValueError, "Antwortbytes"):
            store_source_snapshot(self.build.id, changed, self.archive)
        database.session.rollback()
        absent = copy.deepcopy(self.source)
        del absent["pages"][0]["embedded_maps"]
        self.assertEqual(len(missing_umap_maps(absent)), 1)
        self.assertFalse(source_function_inventory(absent)["capture_complete"])
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Standorte"):
            check_source_functions(absent)
        incomplete = copy.deepcopy(self.source["pages"][0])
        incomplete["embedded_maps"][0]["layers"] = []
        self.assertFalse(umap_records_valid(incomplete))

    def test_external_layer_sources_different_map_identity_and_invalid_coordinates_need_explicit_review(self):
        documents = umap_documents()
        record = umap_configuration(map_url, documents[map_url])
        configuration = copy.deepcopy(record["configuration"])
        configuration["properties"]["urls"]["datalayer_view"] = "http://127.0.0.1/{map_id}/{pk}"
        with self.assertRaisesRegex(ValueError, "ungeprüften Datenabruf"):
            umap_layer_addresses(configuration)
        configuration = copy.deepcopy(record["configuration"])
        configuration["properties"]["datalayers"][0]["properties"]["remoteData"] = {"url": "https://external.example.invalid/"}
        with self.assertRaisesRegex(ValueError, "externen Daten"):
            umap_layer_addresses(configuration)
        with self.assertRaisesRegex(ValueError, "anderen Karte"):
            umap_configuration(map_url.replace("12345", "12346"), documents[map_url])
        data = json.loads(documents[layer_url])
        data["features"][0]["geometry"]["coordinates"] = [12, 500]
        with self.assertRaisesRegex(ValueError, "Originalobjekt"):
            umap_layer(json.dumps(data).encode())
        self.assertIsNone(umap_identity("https://["))
        with (
            patch("app.source_umap_capture.fetch_public", side_effect=SourceUnavailable("not available")),
            self.assertRaisesRegex(SourceUnavailable, "Kartenquelle nicht vollständig"),
        ):
            collect_umap(copy.deepcopy(self.source["pages"][0]), time.monotonic() + 20, {})

    def test_short_original_map_pages_are_not_classified_as_empty_navigation_pages(self):
        page = self.source["pages"][0]
        pages = [{**copy.deepcopy(page), "url": f"https://own-source.example.invalid/{index}"} for index in range(5)]
        result = describe_source_content({"pages": pages})
        self.assertTrue(all("content_state" not in entry for entry in result["pages"]))

    def test_advertised_map_backup_is_saved_byte_for_byte_and_bound_to_its_original_map(self):
        documents = umap_documents()
        configuration = umap_configuration(map_url, documents[map_url])["configuration"]
        configuration["properties"]["embedControl"] = True
        configuration["properties"]["urls"]["map_download"] = "/map/{map_id}/download/"
        documents[map_url] = ('<script id="map-settings" data-settings="' + escape(json.dumps(configuration), quote=True) + '"></script>').encode()
        address = "https://umap.openstreetmap.fr/map/12345/download/"
        backup = {
            "type": "umap",
            "uri": map_url,
            "geometry": configuration["geometry"],
            "properties": {"name": "Original agencies"},
            "layers": [json.loads(documents[layer_url])],
        }
        documents[address] = json.dumps(backup, indent=2).encode() + b"\n"
        archive = self.directory / "backup"
        archive.mkdir(mode=0o700)
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(archive)
            source, _, calls = collect_umap_fixture(documents)
        self.assertEqual(calls.count(address), 1)
        snapshot = store_source_snapshot(self.build.id, source, archive)
        self.assertEqual(snapshot["resources"], 4)
        self.assertEqual(database.session.query(WebsiteSourceResource).filter_by(url=address).one().content, documents[address])
        item = next(entry for entry in original_resource_index(source) if entry["url"] == address)
        self.assertEqual(item["references"], {"0": {"map_backup": [{"map": 0, "control": 0}]}})
        page = source["pages"][0]
        self.assertTrue(umap_records_valid(page))
        page["embedded_maps"][0]["backup"]["text"] += " "
        self.assertFalse(umap_records_valid(page))
