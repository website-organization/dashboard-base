import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from app.rebuild_module_sources import prepared_module_sources
from app.rebuild_plan_dependencies import related_original_pages
from app.rebuild_plan_materials import scope_rebuild_materials


class RebuildPreparedSourceCases(TestCase):
    def test_prepared_module_text_is_exact_and_changed_missing_or_linked_sources_cannot_enter_the_plan(self):
        with TemporaryDirectory() as location:
            site = Path(location)
            path = site / "own.ts"
            text = 'export const own = "Ursprüngliche Zuordnung";\n'
            path.write_text(text)
            digest = hashlib.sha256(text.encode()).hexdigest()
            workspace = SimpleNamespace(site=site)
            files = {"own.ts": digest, "own.png": "a" * 64}
            self.assertEqual(prepared_module_sources(workspace, files), [{"path": "own.ts", "sha256": digest, "content": text}])
            path.write_text("changed")
            with self.assertRaisesRegex(ValueError, "verändert"):
                prepared_module_sources(workspace, files)
            path.unlink()
            with self.assertRaisesRegex(ValueError, "reguläre"):
                prepared_module_sources(workspace, files)
            external = site / "external.ts"
            external.write_text(text)
            path.symlink_to(external)
            with self.assertRaisesRegex(ValueError, "reguläre"):
                prepared_module_sources(workspace, files)

    def test_scope_supplies_only_its_actual_module_text_and_keeps_global_module_identity_outside_the_model_body(self):
        own = {"path": "tour/scene.ts", "content": "export const scene = 1;", "sha256": "a" * 64}
        other = {"path": "other/scene.ts", "content": "export const other = 2;", "sha256": "b" * 64}
        materials = {
            "components": [],
            "files": {entry["path"]: entry["sha256"] for entry in [own, other]},
            "module_sources": [own, other],
            "original_views": {},
            "original_resource_texts": [],
            "panoramas": [{"source_page": 0, "module": own["path"]}],
            "catalogs": [],
            "media": [],
            "form_backend": None,
        }
        original = {"scripts": [], "links": [], "media": [], "interactive_elements": []}
        self.assertEqual(scope_rebuild_materials(materials, original, 0)["module_sources"], [own])
        self.assertEqual(scope_rebuild_materials(materials, None, None)["module_sources"], [])
        self.assertEqual(materials["module_sources"], [own, other])

    def test_conditional_catalog_product_aliases_resolve_to_their_captured_local_page_without_inventing_other_targets(self):
        original = {
            "url": "https://own.example.invalid/",
            "links": [],
            "catalog_states": [
                {"links": [{"url": "https://own.example.invalid/old-product#details"}, {"url": "https://foreign.example.invalid/unknown"}]}
            ],
        }
        product = {
            "url": "https://own.example.invalid/product",
            "aliases": ["https://own.example.invalid/old-product"],
            "title": "Originalprodukt",
            "language": "de",
            "document_sha256": "c" * 64,
        }
        contexts = SimpleNamespace(
            source={"pages": [original, product]},
            indices={original["url"]: 0},
            inventory={"pages": [{"source_page": 0, "capabilities": []}]},
            routes={original["url"]: "index.html", product["url"]: "pages/page-2.html"},
            positions={1: []},
        )
        pages = related_original_pages(contexts, original)
        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["path"], "pages/page-2.html")
        self.assertEqual(pages[0]["matched_original_urls"], ["https://own.example.invalid/old-product"])
        self.assertTrue(pages[0]["separate_rebuild_plan_required"])
