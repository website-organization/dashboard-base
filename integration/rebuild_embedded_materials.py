import copy
import hashlib
from types import SimpleNamespace
from unittest import TestCase

from app.rebuild_component_history import ComponentHistory, component_file_identity
from app.rebuild_plan_dependencies import embedded_original_evidence
from app.rebuild_plan_materials import scope_rebuild_materials
from app.rebuild_prompt import compact_rebuild_context
from app.source_function_inventory import inventory_digest


class EmbeddedMaterialCases(TestCase):
    def fixture(self):
        content = 'import type { Camera } from "../../../shared/panorama-types"; export const tour = {} as Camera;'
        digest = hashlib.sha256(content.encode()).hexdigest()
        components = {
            "shared/panorama.ts": 'import "./panorama-frame"; import "./panorama.css"; import type { Camera } from "./panorama-types";',
            "shared/panorama-frame.ts": 'export const measure = "actual-frame-code";',
            "shared/panorama.css": ".panorama-view { min-height: 260px; }",
            "shared/panorama-types.ts": "export type Camera = object;",
            "shared/unrelated.ts": "export const unrelated = true;",
        }
        source = {"pages": [{"url": "https://own.invalid/", "forms": []}, {"url": "https://own.invalid/tour", "forms": []}]}
        materials = {
            "components": [{"path": path, "content": text} for path, text in components.items()],
            "files": {"tour/tour.ts": digest},
            "module_sources": [{"path": "tour/tour.ts", "sha256": digest, "content": content}],
            "original_views": {"1": [{"width": 390, "sha256": "b" * 64}]},
            "original_resource_texts": [],
            "repository_layout": {"site_root": "all_websites/own", "prepared_paths_relative_to": "site_root"},
            "panoramas": [{"source_page": 1, "module": "tour/tour.ts"}],
            "catalogs": [],
            "location_collections": [],
            "media": [],
            "downloads": [],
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
        contexts = SimpleNamespace(materials=materials, source=source, verified_plans={1: record}, component_history=ComponentHistory(materials, {}))
        related = [{"page_index": 1, "embedded": True}, {"page_index": 0, "embedded": False}]
        return contexts, related

    def test_verified_child_keeps_real_module_frame_css_and_import_evidence_without_promoting_its_capabilities_to_parent(self):
        contexts, related = self.fixture()
        before = copy.deepcopy(contexts.materials)
        evidence = embedded_original_evidence(contexts, related)
        self.assertEqual(len(evidence), 1)
        child = evidence[0]["prepared_materials"]
        self.assertEqual(child["module_sources"], before["module_sources"])
        frame = next(entry for entry in child["components"] if entry["path"] == "shared/panorama-frame.ts")
        self.assertIn("actual-frame-code", frame["content"])
        self.assertTrue(any(entry["path"] == "shared/panorama.css" and "content" in entry for entry in child["components"]))
        self.assertTrue(all(entry["status"] == "RESOLVED" for entry in child["resolved_relative_imports"]))
        self.assertNotIn("original_views", child)
        self.assertNotIn("prepared_visuals", child)
        self.assertEqual(contexts.materials, before)
        parent = scope_rebuild_materials(contexts.materials, contexts.source["pages"][0], 0)
        self.assertEqual(parent["panoramas"], [])
        self.assertNotIn("SHARED_PANORAMA", parent["available_methods"])
        parent_components = {entry["path"]: entry for entry in parent["components"]}
        for entry in child["resolved_relative_imports"]:
            if entry["resolved_module"] in parent_components:
                self.assertEqual(entry["target_sha256"], parent_components[entry["resolved_module"]]["sha256"])
        self.assertEqual(evidence[0]["verified_plan_record_sha256"], contexts.verified_plans[1]["record_sha256"])
        compact = compact_rebuild_context({"groups": [], "capabilities": [], "embedded_original_evidence": evidence})
        self.assertEqual(compact["embedded_original_evidence"], evidence)

    def test_changed_module_bytes_are_rejected_and_returned_materials_cannot_mutate_original_material_registry(self):
        contexts, related = self.fixture()
        evidence = embedded_original_evidence(contexts, related)
        evidence[0]["prepared_materials"]["module_sources"][0]["content"] = "changed"
        self.assertNotEqual(contexts.materials["module_sources"][0]["content"], "changed")
        contexts.materials["module_sources"][0]["content"] = "changed"
        with self.assertRaisesRegex(ValueError, "Modultexte"):
            embedded_original_evidence(contexts, related)

    def test_unverified_child_still_requires_full_original_scope_and_no_materials_never_claim_code_evidence(self):
        contexts, related = self.fixture()
        contexts.materials = None
        self.assertNotIn("prepared_materials", embedded_original_evidence(contexts, related)[0])
        contexts.verified_plans = {}
        contexts.page = lambda index, include_dependencies: {"page_index": index, "full_original_scope": not include_dependencies}
        self.assertEqual(embedded_original_evidence(contexts, related), [{"page_index": 1, "full_original_scope": True}])

    def test_component_byte_identity_stays_distinct_from_full_or_partial_evidence_identity(self):
        content = "export const label = 'Schärfe';"
        digest = hashlib.sha256(content.encode()).hexdigest()
        complete = {"path": "shared/own.ts", "content": content}
        partial = {"path": "node_modules/own/engine.js", "source_sha256": digest, "partial": True, "excerpts": []}
        for entry in [complete, partial]:
            before = copy.deepcopy(entry)
            identity = component_file_identity(entry)
            self.assertEqual(identity["sha256"], digest)
            self.assertEqual(identity["evidence_sha256"], inventory_digest(entry))
            self.assertNotEqual(identity["sha256"], identity["evidence_sha256"])
            self.assertEqual(entry, before)
