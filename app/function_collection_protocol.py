import re


def validate_collection_step(value):
    if not isinstance(value, str) or not re.fullmatch(r"p[0-9]{1,3}:control[0-9]{1,3}", value):
        raise ValueError("Standortkartenprüfung benötigt ihre eigene erfasste Originalfunktion")


def requested_function_collections(plan, page):
    required = {entry["id"] for entry in page["capabilities"] if entry.get("source", {}).get("original_map")}
    selected = {entry["id"]: entry for entry in plan["capabilities"] if entry["id"] in required and entry["status"] == "CASES_REQUIRED"}
    result = {}
    for case in plan["cases"]:
        for step in case["steps"]:
            if step["kind"] != "locations":
                continue
            identifier = step["value"]
            if identifier not in selected or identifier in result or case["id"] not in selected[identifier]["case_ids"]:
                raise ValueError("Standortkartenprüfung besitzt eine fremde, doppelte oder ungeklärte Originalzuordnung")
            result[identifier] = {"case_id": case["id"], "selector": step["selector"]}
    if set(result) != set(selected):
        raise ValueError("Jede als umgesetzt gemeldete Original-Mehrstandortkarte benötigt ihre vollständige eigene Browserprüfung")
    return result
