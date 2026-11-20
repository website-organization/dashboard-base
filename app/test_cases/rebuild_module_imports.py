import hashlib
from copy import deepcopy
from unittest import TestCase

from app.rebuild_module_imports import resolved_prepared_imports


def module_materials():
    content = 'import type { Camera } from "../../../shared/types";\nimport { scene } from "./scene.js";\n'
    return {
        "repository_layout": {"site_root": "all_websites/customer", "prepared_paths_relative_to": "site_root"},
        "module_sources": [
            {"path": "panorama/tour.ts", "content": content, "sha256": hashlib.sha256(content.encode()).hexdigest()},
            {"path": "panorama/scene.ts", "content": "export const scene = 1;", "sha256": hashlib.sha256(b"export const scene = 1;").hexdigest()},
        ],
        "components": [{"path": "shared/types.ts", "content": "export type Camera = number;"}],
    }


class RebuildModuleImportCases(TestCase):
    def test_prepared_relative_imports_resolve_from_the_actual_repository_module_directory_and_preserve_inputs(self):
        materials = module_materials()
        before = deepcopy(materials)
        result = resolved_prepared_imports(materials)
        self.assertEqual([entry["resolved_module"] for entry in result], ["shared/types.ts", "all_websites/customer/panorama/scene.ts"])
        self.assertTrue(all(entry["status"] == "RESOLVED" and len(entry["target_sha256"]) == 64 for entry in result))
        self.assertEqual(result[0]["normalized_path"], "shared/types")
        self.assertEqual(materials, before)

    def test_extra_parent_missing_or_ambiguous_targets_remain_unresolved_instead_of_inventing_a_valid_import(self):
        for change in ["extra_parent", "missing", "ambiguous"]:
            materials = module_materials()
            if change == "extra_parent":
                entry = materials["module_sources"][0]
                entry["content"] = entry["content"].replace("../../../", "../../../../")
                entry["sha256"] = hashlib.sha256(entry["content"].encode()).hexdigest()
            elif change == "missing":
                materials["components"] = []
            else:
                materials["components"].append({"path": "shared/types.tsx", "content": "export type Camera = string;"})
            with self.subTest(change=change):
                result = resolved_prepared_imports(materials)[0]
                self.assertEqual(result["status"], "UNRESOLVED")
                self.assertIsNone(result["resolved_module"])
                self.assertIsNone(result["target_sha256"])

    def test_changed_module_bytes_or_unknown_repository_layout_cannot_produce_bound_import_evidence(self):
        for change in ["bytes", "layout"]:
            materials = module_materials()
            if change == "bytes":
                materials["module_sources"][0]["content"] += "changed"
            else:
                materials["repository_layout"]["prepared_paths_relative_to"] = "unknown"
            with self.subTest(change=change), self.assertRaises(ValueError):
                resolved_prepared_imports(materials)
