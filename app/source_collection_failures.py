import re

from app.source_function_collections import source_function_collections
from app.source_function_inventory import inventory_digest


def collection_failure_details(proof, plan, page, review):
    if proof.get("plan_sha256") != inventory_digest(plan) or not isinstance(proof.get("views"), list) or len(proof["views"]) > 2:
        return []
    try:
        contracts = {entry["id"]: entry for entry in source_function_collections(review, plan, page)}
    except (ValueError, KeyError, TypeError):
        return []
    details = []
    for view in proof.get("views", []):
        if not isinstance(view, dict) or type(view.get("width")) is not int or view["width"] not in {1440, 390}:
            continue
        failures = view.get("collection_failures", [])
        if not isinstance(failures, list) or len(failures) > 8:
            continue
        for failure in failures:
            if not isinstance(failure, dict) or set(failure) != {"id", "case_id", "contract_sha256", "stage", "subject_id", "error"}:
                continue
            contract = contracts.get(failure["id"]) if isinstance(failure["id"], str) else None
            if not contract or any(failure[key] != contract[key] for key in ["id", "case_id", "contract_sha256"]):
                continue
            if not isinstance(failure["error"], str) or not re.fullmatch(r"FUNCTION_[A-Z_]{1,60}", failure["error"]):
                continue
            if not isinstance(failure["stage"], str) or failure["stage"] not in {"locations", "controls", "backgrounds"}:
                continue
            if not isinstance(failure["subject_id"], str) or len(failure["subject_id"]) > 80:
                continue
            cases = [entry for entry in view.get("cases", []) if isinstance(entry, dict) and entry.get("id") == failure["case_id"]]
            if len(cases) != 1 or cases[0].get("status") != "FAILED" or cases[0].get("error") != failure["error"]:
                continue
            if failure["stage"] == "controls" and failure["subject_id"] == "":
                subject = "Kartenbedienung"
            else:
                field = {"locations": "entries", "backgrounds": "backgrounds"}.get(failure["stage"])
                matching = next((entry for entry in contract[field] if entry["id"] == failure["subject_id"]), None) if field else None
                if not matching:
                    continue
                label = "Standort" if field == "entries" else "Kartenhintergrund"
                subject = label + " „" + matching["name"][:180] + "“"
            details.append(f"{subject} ({view['width']}px): {failure['error']}")
    return details[:3]
