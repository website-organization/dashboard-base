from copy import deepcopy

from app.function_case_protocol import validate_function_plan
from app.function_result_protocol import validate_function_results
from app.source_catalog_anchors import catalog_original_anchors
from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_errors import SourceUnavailable
from app.source_function_catalogs import source_function_catalogs
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.source_information_scope import source_information_scope
from integration.source_catalog_fixture import CatalogIntegrationCase


class CatalogFunctionProofCases(CatalogIntegrationCase):
    def test_original_catalog_anchors_require_complete_unique_trigger_and_panel(self):
        page = deepcopy(self.source["pages"][0])
        state = page["catalog_states"][0]
        trigger = page["interactive_elements"][state["control"]]
        self.assertEqual(catalog_original_anchors(page, state), {"trigger": None, "panel": None})
        trigger["attributes"]["id"] = "bt31"
        with self.assertRaises(SourceUnavailable):
            catalog_original_anchors(page, state)
        panel = {"tag": "div", "attributes": {"id": "kat31"}}
        page["interactive_elements"].append(panel)
        self.assertEqual(catalog_original_anchors(page, state), {"trigger": "bt31", "panel": "kat31"})
        for invalid in [deepcopy(panel), {"tag": "a", "attributes": {"id": "bt31"}}]:
            changed = deepcopy(page)
            changed["interactive_elements"].append(invalid)
            with self.subTest(invalid=invalid), self.assertRaises(SourceUnavailable):
                catalog_original_anchors(changed, state)
        panel["tag"] = "span"
        with self.assertRaises(SourceUnavailable):
            catalog_original_anchors(page, state)

    def setUp(self):
        super().setUp()
        prepare_catalog_bindings(self.progress, self.workspace)
        self.mount()
        self.inventory = source_function_inventory(self.source)
        self.page = self.inventory["pages"][0]
        self.selector = self.progress.state["catalog_bindings"][0]["mount_selector"]
        self.plan = {
            "capabilities": [
                {"id": entry["id"], "status": "CASES_REQUIRED", "reason": "Originalzustand", "case_ids": ["catalog"]}
                for entry in self.page["capabilities"]
            ],
            "cases": [
                {
                    "id": "catalog",
                    "path": "index.html",
                    "description": "Originalzuordnungen prüfen",
                    "steps": [
                        {"kind": kind, "selector": self.selector, "value": value, "attribute": ""}
                        for kind, value in [("visible", ""), ("catalog", "p0:catalog0"), ("visible", "")]
                    ],
                }
            ],
        }

    def contracts(self):
        return source_function_catalogs(self.progress.state, self.plan, self.page, self.build.id)

    def result(self, contract):
        entry = contract["entries"][0]
        view = {
            "width": 1440,
            "checks": {key: "PASSED" for key in ["navigation", "layout", "resources", "information"]},
            "cases": [{"id": "catalog", "status": "PASSED", "completed_steps": 3, "failed_step": None, "error": None, "duration_ms": 1}],
            "catalogs": [
                {
                    **{key: contract[key] for key in ["id", "case_id", "contract_sha256"]},
                    "navigation": ["pages/page-2.html"],
                    "controls": {key: "PASSED" for key in ["fragments", "selection", "print"]},
                    "states": [
                        {
                            "id": entry["id"],
                            "response_sha256": entry["response_sha256"],
                            "products": 1,
                            "checks": {key: "PASSED" for key in ["text", "images", "links", "layout", "keyboard"]},
                        }
                    ],
                }
            ],
        }
        return {
            "source_sha256": self.inventory["source_sha256"],
            "plan_sha256": inventory_digest(self.plan),
            "views": [view, {**deepcopy(view), "width": 390}],
        }

    def test_catalog_contract_uses_archived_original_assignments_and_requires_complete_case_mapping(self):
        validate_function_plan(self.plan, {"pages": [self.page]})
        contract = self.contracts()[0]
        self.assertEqual(contract["entries"][0]["products"][0]["path"], "pages/page-2.html")
        self.assertEqual(contract["entries"][0]["products"][0]["image"]["sha256"], self.library[0]["sha256"])
        self.assertEqual(contract["entries"][0]["texts"], self.source["pages"][0]["catalog_states"][0]["text"])
        for kind in ["click", "visible"]:
            changed = deepcopy(self.plan)
            changed["cases"][0]["steps"][1]["kind"] = kind
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate_function_plan(changed, {"pages": [self.page]})
        self.plan["cases"][0]["steps"][1]["selector"] = "body"
        with self.assertRaisesRegex(ValueError, "eindeutig vorbereiteten"):
            self.contracts()

    def test_catalog_result_rejects_missing_changed_and_unexecuted_original_states(self):
        contracts = self.contracts()
        result = self.result(contracts[0])
        self.assertEqual(validate_function_results(result, self.plan, self.inventory, self.page, catalogs=contracts)["status"], "PASSED")
        changes = [({"states": []}), ({"navigation": []}), ({"contract_sha256": "0" * 64}), ({"controls": {}})]
        for fields in changes:
            changed = deepcopy(result)
            changed["views"][0]["catalogs"][0].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                validate_function_results(changed, self.plan, self.inventory, self.page, catalogs=contracts)
        for field, value in [("products", True), ("response_sha256", "0" * 64), ("checks", {"text": "PASSED"})]:
            changed = deepcopy(result)
            changed["views"][1]["catalogs"][0]["states"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_function_results(changed, self.plan, self.inventory, self.page, catalogs=contracts)

    def test_initial_information_scope_defers_only_catalog_labels_to_mandatory_state_checks(self):
        review = {**self.progress.state, "response": {"files": self.workspace.snapshot()}}
        information = source_information_scope(review, self.page)
        self.assertIn("OurCompany", information["texts"])
        self.assertNotIn("Auftauanlagen", information["texts"])
        original = self.progress.state["catalog_bindings"][0]["source_sha256"]
        self.progress.state["catalog_bindings"][0]["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "aktuellen gesicherten"):
            self.contracts()
        self.progress.state["catalog_bindings"][0]["source_sha256"] = original
        self.progress.state["media_library"] = []
        with self.assertRaisesRegex(ValueError, "noch unvollständig"):
            self.contracts()
