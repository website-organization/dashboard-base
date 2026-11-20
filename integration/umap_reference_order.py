import copy
import json
from unittest.mock import patch

from app.database import database
from app.models import WebsiteBuild
from app.probe_protocol import source_result
from app.source_function_inventory import inventory_digest
from app.source_umap_assets import embedded_map_assets
from app.source_umap_contract import umap_records_valid
from integration.fixtures import approved_customer
from integration.support import IntegrationCase
from integration.umap_fixture import collect_umap_fixture, layer_url, umap_documents


class UmapReferenceOrderCases(IntegrationCase):
    def test_sql_object_key_order_preserves_all_map_references_but_missing_duplicate_changed_and_reassigned_references_fail(self):
        documents = umap_documents()
        layer = json.loads(documents[layer_url])
        properties = layer["features"][0]["properties"]
        properties.update(
            zreference="https://agency.example.invalid/last",
            areference="https://agency.example.invalid/first",
            description="{{https://assets.example.invalid/photo.jpg}} [[https://agency.example.invalid/contact|Contact]]",
        )
        second = copy.deepcopy(layer["features"][0])
        second["properties"]["name"] = "Second original agency"
        layer["features"].append(second)
        documents[layer_url] = json.dumps(layer).encode()
        with patch("app.source_capture_archive.capture", None):
            source, _, _ = collect_umap_fixture(documents)
        self.assertTrue(source_result(source))
        approved_customer(1)
        build = database.session.query(WebsiteBuild).one()
        build.review = {"source": source}
        database.session.commit()
        database.session.expire_all()
        restored = database.session.get(WebsiteBuild, build.id).review["source"]
        self.assertEqual(inventory_digest(restored), inventory_digest(source))
        page = restored["pages"][0]
        self.assertNotEqual(page["embedded_map_assets"], embedded_map_assets(page["embedded_maps"]))
        self.assertTrue(source_result(restored))
        self.assertEqual(page["embedded_maps"][0]["layers"][0]["data"]["features"][1]["properties"]["name"], "Second original agency")
        for mutation in ["missing", "duplicate", "changed", "reassigned", "feature_order", "missing_image"]:
            changed = copy.deepcopy(page)
            references = changed["embedded_map_assets"]
            if mutation == "missing":
                references.pop()
            elif mutation == "duplicate":
                references.append(copy.deepcopy(references[0]))
            elif mutation == "changed":
                references[0]["url"] = "https://other.example.invalid/"
            elif mutation == "reassigned":
                references[0]["source_path"] = ["configuration", "properties", "invented"]
            elif mutation == "feature_order":
                changed["embedded_maps"][0]["layers"][0]["data"]["features"].reverse()
            else:
                changed["media"] = [entry for entry in changed["media"] if entry["kind"] != "map-popup"]
            with self.subTest(mutation=mutation):
                self.assertFalse(umap_records_valid(changed))
