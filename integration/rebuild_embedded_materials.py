import copy
from types import SimpleNamespace
from unittest import TestCase

from app.rebuild_plan_dependencies import embedded_original_evidence
from app.rebuild_plan_materials import scope_rebuild_materials
from app.rebuild_prompt import compact_rebuild_context


class EmbeddedMaterialCases(TestCase):
    def fixture(self):
        components = {
            "shared/panorama.ts": 'import "./panorama-frame"; import "./panorama.css";',
            "shared/panorama-frame.ts": 'export const measure = "actual-frame-code";',
            "shared/panorama.css": ".panorama-view { min-height: 260px; }",
        }
        source = {"pages": [{"url": "https://own.invalid/", "forms": []}, {"url": "https://own.invalid/tour", "panoramas": [{}]}]}
        materials = {
            "phase": "ORIGINAL_PLANNING",
            "components": [{"path": path, "content": text} for path, text in components.items()],
            "original_views": {"1": [{"width": 390, "sha256": "b" * 64}]},
            "original_resource_texts": [],
            "repository_layout": {"site_root": "all_websites/own", "prepared_paths_relative_to": "site_root"},
            "form_backend": None,
        }
        record = {
            "page_index": 1,
            "path": "pages/tour.html",
            "source_sha256": "a" * 64,
            "coverage_sha256": "b" * 64,
            "required_positions": 3,
            "required_occurrences": 5,
            "input_sha256": "c" * 64,
            "record_sha256": "d" * 64,
        }
        contexts = SimpleNamespace(materials=materials, source=source, verified_plans={1: record})
        related = [{"page_index": 1, "embedded": True}, {"page_index": 0, "embedded": False}]
        return contexts, related

    def test_planned_child_keeps_component_evidence_without_promoting_its_capabilities_to_parent(self):
        contexts, related = self.fixture()
        before = copy.deepcopy(contexts.materials)
        evidence = embedded_original_evidence(contexts, related)
        self.assertEqual(len(evidence), 1)
        child = evidence[0]["prepared_materials"]
        self.assertEqual(child["components"], before["components"])
        self.assertIn("SHARED_PANORAMA", child["available_methods"])
        self.assertNotIn("module_sources", child)
        self.assertNotIn("original_views", child)
        self.assertNotIn("prepared_visuals", child)
        self.assertEqual(contexts.materials, before)
        parent = scope_rebuild_materials(contexts.materials, contexts.source["pages"][0], 0)
        self.assertNotIn("SHARED_PANORAMA", parent["available_methods"])
        self.assertEqual(evidence[0]["verified_plan_record_sha256"], contexts.verified_plans[1]["record_sha256"])
        compact = compact_rebuild_context({"groups": [], "capabilities": [], "embedded_original_evidence": evidence})
        self.assertEqual(compact["embedded_original_evidence"], evidence)

    def test_returned_component_evidence_cannot_mutate_original_material_registry(self):
        contexts, related = self.fixture()
        evidence = embedded_original_evidence(contexts, related)
        evidence[0]["prepared_materials"]["components"][0]["content"] = "changed"
        self.assertNotEqual(contexts.materials["components"][0]["content"], "changed")

    def test_unplanned_child_still_requires_full_original_scope_and_no_materials_never_claim_code_evidence(self):
        contexts, related = self.fixture()
        contexts.materials = None
        self.assertNotIn("prepared_materials", embedded_original_evidence(contexts, related)[0])
        contexts.verified_plans = {}
        contexts.page = lambda index, include_dependencies: {"page_index": index, "full_original_scope": not include_dependencies}
        self.assertEqual(embedded_original_evidence(contexts, related), [{"page_index": 1, "full_original_scope": True}])
