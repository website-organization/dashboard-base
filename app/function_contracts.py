from copy import deepcopy

from app.function_contract_cases import executable_contract_cases
from app.function_inventory import function_inventory
from app.function_map_protocol import requested_function_maps
from app.pipeline_failure_types import external_failure, round_failures
from app.presentation_context import presentation_paths
from app.source_function_catalogs import source_function_catalogs
from app.source_function_collections import source_function_collections
from app.source_function_downloads import source_function_downloads
from app.source_function_forms import source_function_forms
from app.source_function_inventory import inventory_digest
from app.source_function_tours import source_function_tours
from app.source_information_scope import source_information_scope
from app.update_information_scope import update_information_scope


def prepare_function_contracts(progress, workspace):
    review = {**progress.state, "candidate_files": {entry["path"]: entry["sha256"] for entry in workspace.snapshot()}}
    review["contract_planning"] = True
    inventory = function_inventory(review)
    prepared = {}
    for page in inventory["pages"]:
        key = str(page["source_page"])
        plan = review.get("function_planning", {}).get("pages", {}).get(key)
        if plan is None:
            continue
        payload, issues = prepare_page_contract(progress, review, inventory, page, plan)
        prepared[key] = {"payload": payload, "issues": issues, "website_sha256": workspace.fingerprint()}
    progress.save("FUNCTION_CONTRACTS_PLANNED", function_contracts=prepared, candidate_files=review["candidate_files"])
    return prepared


def prepare_page_contract(progress, review, inventory, page, plan):
    issues = list(inventory.get("ownership_findings", [])) if page["source_page"] == 0 else []
    payload = {
        "source_sha256": inventory["source_sha256"],
        "plan_sha256": inventory_digest(plan),
        "path": page["path"],
        "cases": deepcopy(plan["cases"]),
        "information": {"paths": [page["path"]], "texts": [], "media": []},
    }
    options = {
        "information": lambda: update_information_scope(review, page) if review.get("update_plan") else source_information_scope(review, page),
        "presentation": lambda: {"policy": 1, "paths": presentation_paths(review, page)},
        "tours": lambda: source_function_tours(review, plan, page, issues),
        "downloads": lambda: source_function_downloads(review, plan, page, issues),
        "forms": lambda: source_function_forms(review, plan, page, issues),
        "maps": lambda: requested_function_maps(plan, page),
        "catalogs": lambda: source_function_catalogs(review, plan, page, progress.build_id),
        "collections": lambda: source_function_collections(review, plan, page, issues),
    }
    for name, prepare in options.items():
        try:
            value = prepare()
            if value and (name != "presentation" or value["paths"] is not None):
                payload[name] = value
        except round_failures as error:
            issues.append(
                {
                    "path": page["path"],
                    "source_page": page["source_page"],
                    "code": "check-not-executable",
                    "check": name,
                    "message": str(error)[:4000],
                    "external": external_failure(error),
                }
            )
    executable_contract_cases(payload, issues)
    return payload, issues


def frozen_function_payload(review, plan, page):
    record = review.get("function_contracts", {}).get(str(page["source_page"]))
    if not record or record["payload"]["plan_sha256"] != inventory_digest(plan):
        raise ValueError("Vollständiger eingefrorener Prüfvertrag der eigenen Seite fehlt")
    return deepcopy(record["payload"])


def bind_function_contracts(review):
    contracts = deepcopy(review.get("function_contracts", {}))
    exports = review.get("validated_downloads", {}).get("files", {})
    for entry in contracts.values():
        for contract in entry["payload"].get("downloads", []):
            if content := exports.get(contract["path"]):
                contract.update(content)
                contract["contract_sha256"] = inventory_digest({key: value for key, value in contract.items() if key != "contract_sha256"})
    return contracts
