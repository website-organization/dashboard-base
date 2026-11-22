from unittest import TestCase

from app.rebuild_component_history import ComponentHistory
from app.rebuild_plan_materials import scope_rebuild_materials
from app.source_function_inventory import inventory_digest


class ComponentHistoryCases(TestCase):
    def materials(self, style, unrelated):
        components = [
            {"path": "shared/navigation.ts", "content": 'import "./navigation.css";'},
            {"path": "shared/navigation.css", "content": style},
            {"path": "shared/location-collection.ts", "content": unrelated},
        ]
        return {
            "components": components,
            "components_sha256": inventory_digest(components),
            "interactions": [{"kind": "NAVIGATION", "source_page": 0, "module": "nav.ts"}],
            "form_backend": {"version": 1},
            "preview_form_contracts": {"0": [{"form_id": "p0:form0"}]},
            "original_views": {},
            "original_resource_texts": [],
            "media": [],
        }

    def test_verified_http_form_reuses_only_unchanged_navigation_and_restarts_with_exact_review_input(self):
        first = self.materials("nav{color:black}", "old")
        latest = self.materials("nav{color:black}", "new")
        original = {"forms": [{"method": "post"}]}
        prior = scope_rebuild_materials(first, original, 0)
        self.assertNotIn("content", prior["components"][2])
        history = ComponentHistory(latest, {"materials": first})
        restored = ComponentHistory(latest, {"component_registries": history.records})
        self.assertEqual(scope_rebuild_materials(latest, original, 0, restored), prior)
        self.assertEqual(scope_rebuild_materials(latest, None, None, restored)["components"], latest["components"])
        partial = scope_rebuild_materials(latest, {"forms": [{}, {}]}, 0, restored)
        self.assertEqual(partial["components"], latest["components"])
        changed = self.materials("nav{color:white}", "new")
        later = ComponentHistory(changed, {"component_registries": history.records})
        self.assertEqual(scope_rebuild_materials(changed, original, 0, later)["components_sha256"], changed["components_sha256"])
        altered = {**history.records[0], "files": []}
        with self.assertRaisesRegex(ValueError, "verändert"):
            ComponentHistory(latest, {"component_registries": [altered]})
