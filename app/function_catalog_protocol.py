import re


def validate_catalog_step(value):
    if not isinstance(value, str) or not re.fullmatch(r"p[0-9]{1,3}:catalog0", value):
        raise ValueError("Katalogprüfung benötigt ihre eigene erfasste Originalseite")


def requested_function_catalogs(plan, page):
    controls = {entry["id"] for entry in page["capabilities"] if entry.get("source", {}).get("catalog_state")}
    steps = [(case, step) for case in plan["cases"] for step in case["steps"] if step["kind"] == "catalog"]
    if not controls:
        if steps:
            raise ValueError("Katalogprüfung besitzt keine vollständig erfassten Originalzustände")
        return {}
    identifier = f"p{page['source_page']}:catalog0"
    if len(steps) != 1 or steps[0][1]["value"] != identifier:
        raise ValueError("Alle Original-Katalogzustände benötigen genau eine vollständige eigene Browserprüfung")
    case, step = steps[0]
    selected = {entry["id"]: entry for entry in plan["capabilities"] if entry["id"] in controls}
    if set(selected) != controls or any(entry["status"] != "CASES_REQUIRED" or case["id"] not in entry["case_ids"] for entry in selected.values()):
        raise ValueError("Jeder nachgeladene Original-Anwendungsfall muss seiner vollständigen Zustandsprüfung zugeordnet sein")
    return {identifier: {"case_id": case["id"], "selector": step["selector"]}}
