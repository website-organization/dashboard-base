from copy import deepcopy

from app.source_function_inventory import inventory_digest


def cached_function_contracts(review, plan, page, group):
    if review.get("contract_planning") or "function_contracts" not in review:
        return None
    entry = review["function_contracts"].get(str(page["source_page"]))
    if not entry or entry["payload"]["plan_sha256"] != inventory_digest(plan):
        raise ValueError("Funktionsvertrag fehlt im eingefrorenen Prüfplan")
    return deepcopy(entry["payload"].get(group, []))
