import posixpath
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from app.agent_workspace import AgentWorkspace
from app.rebuild_module_sources import prepared_repository_layout
from app.rebuild_plan_dependencies import related_original_pages


class RebuildPreparedSourceCases(TestCase):
    def test_prepared_module_imports_resolve_from_the_own_site_inside_the_real_shared_repository_layout(self):
        with TemporaryDirectory() as location:
            workspace = AgentWorkspace(Path(location), "own-source")
            layout = prepared_repository_layout(workspace)
            self.assertEqual(layout["site_root"], "all_websites/own-source")
            self.assertEqual(layout["prepared_paths_relative_to"], "site_root")
            self.assertEqual(layout["component_paths_relative_to"], "repository_root")
            module = posixpath.join(layout["site_root"], "source-panorama-own/tour.ts")
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(module), "../../../shared/panorama-types"))
            self.assertEqual(resolved, "shared/panorama-types")
            media = posixpath.normpath(posixpath.join(posixpath.dirname(module), "../assets/own.webp"))
            self.assertEqual(media, "all_websites/own-source/assets/own.webp")
            workspace.site = workspace.root / "foreign"
            with self.assertRaisesRegex(ValueError, "zugeordnete Website-Struktur"):
                prepared_repository_layout(workspace)
            workspace.site = workspace.root.parent / "outside"
            with self.assertRaises(ValueError):
                prepared_repository_layout(workspace)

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
