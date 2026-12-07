import re

from app.source_download_urls import source_download_control


def validate_download_step(value):
    if not isinstance(value, str) or not re.fullmatch(r"p[0-9]{1,3}:control[0-9]{1,5}|change:[a-z0-9][a-z0-9_-]{0,63}", value):
        raise ValueError("Browser-Download benötigt eine erfasste eigene Originalfunktion")


def requested_function_downloads(plan, page):
    available = {
        entry["id"]: entry.get("source", {})
        for entry in page["capabilities"]
        if entry["kind"] == "CONTROL" and source_download_control(entry.get("source", {}))
    }
    selected = {}
    for case in plan["cases"]:
        for step in case["steps"]:
            if step["kind"] != "download":
                continue
            identifier = step["value"]
            if identifier not in available or identifier in selected:
                raise ValueError("Downloadnachweis benötigt genau einen eigenen Browserablauf pro Originalfunktion")
            selected[identifier] = {"case_id": case["id"], "source": available[identifier]}
    for capability in plan["capabilities"]:
        identifier = capability["id"]
        if (
            identifier in available
            and capability["status"] == "CASES_REQUIRED"
            and (identifier not in selected or selected[identifier]["case_id"] not in capability["case_ids"])
        ):
            raise ValueError("Originaldownload benötigt seine tatsächliche Datei- und Dateinamenprüfung")
    return selected
