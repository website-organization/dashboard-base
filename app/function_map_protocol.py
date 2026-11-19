import re

from app.source_maps import map_frame_url


def requested_function_maps(plan, page):
    available = {entry["id"]: entry for entry in page.get("maps", [])}
    urls = {entry["frame_url"]: entry for entry in available.values()}
    selected = {}
    for case in plan["cases"]:
        for step in case["steps"]:
            if step["kind"] != "frame" or not step["value"].startswith("https:"):
                continue
            entry = urls.get(step["value"])
            if not entry or not map_frame_url(step["value"]) or entry["id"] in selected:
                raise ValueError("Externe Kartenprüfung benötigt genau ihren bestätigten Originalstandort und eigenen Browserfall")
            selected[entry["id"]] = {key: entry[key] for key in ["id", "frame_url", "route_url"]} | {"case_id": case["id"]}
    for capability in plan["capabilities"]:
        identifier = capability["id"]
        if identifier in available and capability["status"] == "SUPPORT_ONLY":
            raise ValueError("Originalkartenkonfiguration darf nicht als reine Bibliotheksunterstützung entfallen")
        if (
            identifier in available
            and capability["status"] == "CASES_REQUIRED"
            and (identifier not in selected or selected[identifier]["case_id"] not in capability["case_ids"])
        ):
            raise ValueError("Kartenersatz benötigt seinen tatsächlich geladenen Originalstandort")
    if any(not re.fullmatch(r"p[0-9]{1,3}:script[0-9]{1,3}", identifier) for identifier in selected):
        raise ValueError("Kartenprüfung gehört nicht zu einer eigenen Originalfunktion")
    return list(selected.values())
