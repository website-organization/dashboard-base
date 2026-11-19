from unittest import TestCase

from app.rebuild_plan_materials import scope_rebuild_materials
from app.source_function_inventory import inventory_digest


class RebuildMaterialScopeCases(TestCase):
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
        original = {"media": [], "interactive_elements": [], "links": []}
        selected = scope_rebuild_materials(materials, original, 1)
        self.assertEqual(selected["components"], components)
        self.assertIn("SHARED_PANORAMA", selected["available_methods"])
        other = scope_rebuild_materials(materials, original, 0)
        self.assertEqual(other["components"], [{"path": components[0]["path"], "sha256": inventory_digest(components[0])}])
        self.assertEqual(materials["components"], components)
        materials["form_backend"] = {"build_id": 1, "version": 1, "source_sha256": "a" * 64}
        unrelated = scope_rebuild_materials(materials, original, 0)
        self.assertIsNone(unrelated["form_backend"])
        self.assertNotIn("OWN_FORM_BACKEND", unrelated["available_methods"])
        self.assertNotIn("content", unrelated["components"][0])
        form_page = scope_rebuild_materials(materials, {**original, "forms": [{"method": "post"}]}, 0)
        self.assertEqual(form_page["form_backend"], materials["form_backend"])
        self.assertIn("OWN_FORM_BACKEND", form_page["available_methods"])
        self.assertEqual(form_page["components"], components)
        materials["location_collections"] = [{"source_page": 0, "module": "own-map.ts"}]
        self.assertEqual(scope_rebuild_materials(materials, original, 0)["components"], components)
        materials["location_collections"] = []
        self.assertEqual(scope_rebuild_materials(materials, {**original, "embedded_maps": [{}]}, 0)["components"], components)
        self.assertEqual(scope_rebuild_materials(materials, None, None)["form_backend"], materials["form_backend"])
