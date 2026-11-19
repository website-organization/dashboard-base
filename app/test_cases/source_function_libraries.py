import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.source_function_components import function_component_brief, function_website_identity, shared_function_components


class SourceFunctionLibraryCases(TestCase):
    def test_bounded_large_installed_map_engine_remains_readable_hashed_and_rejects_oversized_or_changed_dependencies(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "shared").mkdir()
            (root / "shared/own-map.ts").write_text('import "own-map-engine";')
            package = root / "node_modules/own-map-engine"
            package.mkdir(parents=True)
            (package / "package.json").write_text(json.dumps({"name": "own-map-engine", "main": "map.js", "version": "1"}))
            engine = package / "map.js"
            original = "void 0;" * 60000 + 'element.addEventListener("click", showOwnLocation);'
            engine.write_text(original)
            values = shared_function_components(root)
            self.assertEqual(next(entry["content"] for entry in values if entry["path"].endswith("map.js")), original)
            brief = next(entry for entry in function_component_brief(values) if entry["path"].endswith("map.js"))
            self.assertTrue(brief["partial"])
            self.assertTrue(any("showOwnLocation" in entry["content"] for entry in brief["excerpts"]))
            identity = function_website_identity("a" * 64, values)
            engine.write_text(original + "void 1;")
            self.assertNotEqual(function_website_identity("a" * 64, shared_function_components(root)), identity)
            engine.write_bytes(b"x" * 524289)
            with self.assertRaises(ValueError):
                shared_function_components(root)
