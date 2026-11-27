import json
from unittest import TestCase

from app.rebuild_plan_materials import scope_rebuild_materials
from app.rebuild_prompt import compact_rebuild_context, decoded_original_value
from app.test_cases.source_maps import original_map_fixture


class RebuildMaterialScopeCases(TestCase):
    def test_approved_location_replacement_preserves_source_identity_and_does_not_authorize_other_map_providers(self):
        source, _, _ = original_map_fixture()
        original = source["pages"][0]
        materials = {
            "components": [],
            "original_views": {},
            "original_resource_texts": [],
            "panoramas": [],
            "catalogs": [],
            "media": [],
            "form_backend": None,
        }
        own = scope_rebuild_materials(materials, original, 0)
        self.assertIn("APPROVED_OSM_LOCATION", own["available_methods"])
        self.assertEqual(own["map_replacements"][0]["original_runtime"], "UNVERIFIED_CONFIGURATION_ONLY")
        self.assertEqual(own["map_replacements"][0]["latitude"], 51.19237)
        self.assertEqual(own["map_replacements"][0]["longitude"], 6.44233)
        original["scripts"][0]["url"] = "https://maps.google.com/maps/api/js"
        other = scope_rebuild_materials(materials, original, 0)
        self.assertNotIn("APPROVED_OSM_LOCATION", other["available_methods"])
        self.assertNotIn("map_replacements", other)
        self.assertNotIn("map_replacements", scope_rebuild_materials(materials, None, None))

    def test_dynamic_page_feasibility_receives_actual_components_instead_of_only_unreadable_hashes(self):
        components = [{"path": "shared/panorama.ts", "content": "export const ownEvidence = 'complete original scene binding';"}]
        materials = {
            "components": components,
            "original_views": {},
            "original_resource_texts": [],
            "panoramas": [{"source_page": 1, "module": "own-tour.ts"}],
            "catalogs": [],
            "media": [],
            "form_backend": None,
        }
        materials["phase"] = "ORIGINAL_PLANNING"
        original = {"media": [], "interactive_elements": [], "links": [], "panoramas": [{}]}
        selected = scope_rebuild_materials(materials, original, 1)
        self.assertEqual(selected["components"], components)
        self.assertIn("SHARED_PANORAMA", selected["available_methods"])
        other = scope_rebuild_materials(materials, {**original, "panoramas": []}, 0)
        self.assertEqual(other["components"], components)
        self.assertNotIn("SHARED_PANORAMA", other["available_methods"])
        self.assertEqual(materials["components"], components)
        materials["form_backend"] = {"build_id": 1, "version": 1, "source_sha256": "a" * 64}
        unrelated = scope_rebuild_materials(materials, original, 0)
        self.assertIsNone(unrelated["form_backend"])
        self.assertNotIn("OWN_FORM_BACKEND", unrelated["available_methods"])
        self.assertEqual(unrelated["components"], components)
        form_page = scope_rebuild_materials(materials, {**original, "forms": [{"method": "post"}]}, 0)
        self.assertEqual(form_page["form_backend"], materials["form_backend"])
        self.assertIn("OWN_FORM_BACKEND", form_page["available_methods"])
        self.assertEqual(scope_rebuild_materials(materials, None, None)["form_backend"], materials["form_backend"])

    def test_shared_catalog_response_values_decode_exactly_without_losing_unique_control_fields_or_original_positions(self):
        repeated = [{"title": "Authentischer Produktname " * 30, "links": ["https://own.example.invalid/item"] * 10}]
        capabilities = [{"id": "p0:control" + str(index), "source": {"id": index, "products": repeated}} for index in range(8)]
        item = {"id": "own-position", "kind": "TEXT", "source": "Unveränderte eigene Information", "origins": [{"page": 0}]}
        context = {"groups": [{"kind": "TEXT", "items": [item]}], "capabilities": capabilities}
        compact = compact_rebuild_context(context)
        self.assertTrue(compact["source_values"])
        self.assertLess(len(json.dumps(compact)), len(json.dumps(context)) / 2)
        for actual, expected in zip(compact["capabilities"], capabilities, strict=True):
            decoded = decoded_original_value(actual["source_tree"], {item["id"]: item}, compact["source_values"])
            self.assertEqual(decoded, expected["source"])
        self.assertEqual(context["capabilities"], capabilities)
        self.assertEqual(compact["groups"][0]["items"][0]["source"], item["source"])
        with self.assertRaisesRegex(ValueError, "Originalwert fehlt"):
            decoded_original_value({"shared": "unknown"}, {}, compact["source_values"])
