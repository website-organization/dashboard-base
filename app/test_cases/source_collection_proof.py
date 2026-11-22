from copy import deepcopy
from unittest import TestCase

from app.function_case_protocol import validate_function_plan
from app.function_result_protocol import validate_function_results
from app.source_collection_failures import collection_failure_details
from app.source_function_collections import collection_nodes, source_function_collections
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.source_map_bindings import map_binding_files
from app.test_cases.source_map_bindings import prepared_map_fixture


class SourceCollectionProofCases(TestCase):
    def setUp(self):
        source, media, _ = prepared_map_fixture()
        _, bindings = map_binding_files(source, [media])
        self.review = {"source": source, "media_library": [media], "map_bindings": bindings}
        self.inventory = source_function_inventory(source)
        self.page = self.inventory["pages"][0]
        self.identifier = next(entry["id"] for entry in self.page["capabilities"] if entry["source"].get("original_map"))
        self.plan = {
            "capabilities": [{"id": self.identifier, "status": "CASES_REQUIRED", "reason": "Originalkarte", "case_ids": ["locations"]}],
            "cases": [
                {
                    "id": "locations",
                    "path": "index.html",
                    "description": "Originalstandorte vollständig bedienen",
                    "steps": [
                        {"kind": kind, "selector": bindings[0]["mount_selector"], "value": value, "attribute": ""}
                        for kind, value in [("visible", ""), ("locations", self.identifier), ("visible", "")]
                    ],
                }
            ],
        }

    def result(self, contract):
        controls = ["activation", "zoom", "bounds", "filter", "fullscreen", "search", "location", "measurement", "print"]
        view = {
            "width": 1440,
            "checks": {key: "PASSED" for key in ["navigation", "layout", "resources", "information"]},
            "cases": [{"id": "locations", "status": "PASSED", "completed_steps": 3, "failed_step": None, "error": None, "duration_ms": 1}],
            "collections": [
                {
                    **{key: contract[key] for key in ["id", "case_id", "contract_sha256"]},
                    "entries": [
                        {
                            "id": entry["id"],
                            "source_sha256": entry["source_sha256"],
                            "images": len(entry["images"]),
                            "checks": {key: "PASSED" for key in ["text", "images", "links", "layout", "keyboard", "marker"]},
                        }
                        for entry in contract["entries"]
                    ],
                    "controls": dict.fromkeys(controls, "PASSED"),
                    "backgrounds": [{"id": entry["id"], "tile_sha256": "1" * 64} for entry in contract["backgrounds"]],
                }
            ],
        }
        return {
            "source_sha256": self.inventory["source_sha256"],
            "plan_sha256": inventory_digest(self.plan),
            "views": [view, {**deepcopy(view), "width": 390}],
        }

    def test_original_map_requires_its_own_complete_case_and_source_bound_contract_instead_of_generic_visibility(self):
        validate_function_plan(self.plan, {"pages": [self.page]})
        contracts = source_function_collections(self.review, self.plan, self.page)
        self.assertEqual(contracts[0]["entries"][0]["name"], "Original agency")
        self.assertEqual(contracts[0]["entries"][0]["images"][0]["sha256"], self.review["media_library"][0]["sha256"])
        self.assertEqual(
            len(
                collection_nodes(
                    [
                        {
                            "kind": "element",
                            "tag": "p",
                            "children": [{"kind": "element", "tag": "a", "href": "https://own.example.invalid/", "children": []}],
                        }
                    ],
                    "element",
                )
            ),
            2,
        )
        changed = deepcopy(self.plan)
        changed["cases"][0]["steps"][1]["kind"] = "click"
        with self.assertRaises(ValueError):
            validate_function_plan(changed, {"pages": [self.page]})
        changed = deepcopy(self.review)
        changed["media_library"][0]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            source_function_collections(changed, self.plan, self.page)
        changed = deepcopy(self.plan)
        changed["cases"][0]["steps"][1]["selector"] = "body"
        with self.assertRaises(ValueError):
            source_function_collections(self.review, changed, self.page)

    def test_missing_changed_partial_or_foreign_location_proofs_cannot_unlock_original_map_acceptance(self):
        contracts = source_function_collections(self.review, self.plan, self.page)
        result = self.result(contracts[0])
        self.assertEqual(validate_function_results(result, self.plan, self.inventory, self.page, collections=contracts)["status"], "PASSED")
        for field, value in [("entries", []), ("controls", {}), ("backgrounds", []), ("contract_sha256", "0" * 64)]:
            changed = deepcopy(result)
            changed["views"][0]["collections"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_function_results(changed, self.plan, self.inventory, self.page, collections=contracts)
        for field, value in [("source_sha256", "0" * 64), ("images", True), ("checks", {"text": "PASSED"})]:
            changed = deepcopy(result)
            changed["views"][1]["collections"][0]["entries"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_function_results(changed, self.plan, self.inventory, self.page, collections=contracts)
        with self.assertRaises(ValueError):
            validate_function_results(result, self.plan, self.inventory, self.page)
        contract = {**contracts[0], "export_points": [{"name_sha256": "a" * 64, "description_sha256": "b" * 64, "elevation": None}]}
        result = self.result(contract)
        for view in result["views"]:
            with self.assertRaises(ValueError):
                validate_function_results(result, self.plan, self.inventory, self.page, collections=[contract])
            view["collections"][0]["controls"]["data_exports"] = "PASSED"
        validate_function_results(result, self.plan, self.inventory, self.page, collections=[contract])
        contract["backup_sha256"] = "b" * 64
        for view in result["views"]:
            with self.assertRaises(ValueError):
                validate_function_results(result, self.plan, self.inventory, self.page, collections=[contract])
            view["collections"][0]["controls"]["map_backup"] = "PASSED"
        validate_function_results(result, self.plan, self.inventory, self.page, collections=[contract])

    def test_map_failure_names_only_its_bound_original_subject_and_rejects_foreign_or_unexecuted_diagnostics(self):
        contract = source_function_collections(self.review, self.plan, self.page)[0]
        result = self.result(contract)
        code = "FUNCTION_COLLECTION_TILES_UNSTABLE"
        failure = {
            **{key: contract[key] for key in ["id", "case_id", "contract_sha256"]},
            "stage": "backgrounds",
            "subject_id": contract["backgrounds"][0]["id"],
            "error": code,
        }
        result["views"][0]["collection_failures"] = [failure]
        self.assertEqual(collection_failure_details(result, self.plan, self.page, self.review), [])
        result["views"][0]["cases"][0].update(status="FAILED", error=code, completed_steps=1, failed_step=1)
        details = collection_failure_details(result, self.plan, self.page, self.review)
        self.assertEqual(len(details), 1)
        self.assertIn("Kartenhintergrund „OpenStreetMap“ (1440px)", details[0])
        for key, value in [("contract_sha256", "0" * 64), ("subject_id", "foreign"), ("stage", []), ("error", "private token=secret")]:
            changed = deepcopy(result)
            changed["views"][0]["collection_failures"][0][key] = value
            with self.subTest(key=key):
                self.assertEqual(collection_failure_details(changed, self.plan, self.page, self.review), [])
