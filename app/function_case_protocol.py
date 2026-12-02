import re
from collections import Counter

from app.function_case_paths import required_case_paths
from app.function_catalog_protocol import requested_function_catalogs
from app.function_collection_protocol import requested_function_collections
from app.function_download_protocol import requested_function_downloads
from app.function_form_protocol import requested_function_forms
from app.function_map_protocol import requested_function_maps
from app.function_step_kinds import assertions
from app.function_step_validation import bounded_string, validate_function_step
from app.function_tour_protocol import requested_function_tours

case_identifier_pattern = r"[a-z0-9][a-z0-9_-]{0,63}"


def validate_function_case(value, paths):
    if not isinstance(value, dict) or set(value) != {"id", "path", "description", "steps"}:
        raise ValueError("Browser-Funktionsfall benötigt seine vollständigen gebundenen Angaben")
    if not isinstance(value["id"], str) or not re.fullmatch(case_identifier_pattern, value["id"]):
        raise ValueError("Browser-Funktionsfall benötigt eine eindeutige begrenzte Kennung")
    if not bounded_string(value["path"], 150) or value["path"] not in paths or not bounded_string(value["description"], 1000):
        raise ValueError("Browser-Funktionsfall gehört nicht zu einer erfassten Website-Seite")
    steps = value["steps"]
    if not isinstance(steps, list) or not 3 <= len(steps) <= 48:
        raise ValueError("Browser-Funktionsfall benötigt begrenzte Schritte mit Vorher- und Nachherprüfung")
    changed, before, after = False, False, False
    for step in steps:
        validate_function_step(step)
        kind = step["kind"]
        if kind in assertions:
            if changed:
                after = True
            else:
                before = True
        elif before:
            changed = True
    if not before or not changed or not after:
        raise ValueError("Browser-Funktionsfall muss Ausgangszustand, Bedienung und Ergebnis tatsächlich prüfen")
    return value


def validate_function_plan(value, inventory):
    if not isinstance(value, dict) or set(value) != {"capabilities", "cases"}:
        raise ValueError("Vollständiges Originalfunktions-Prüfprogramm fehlt")
    if not isinstance(value["cases"], list) or len(value["cases"]) > 128 or not isinstance(value["capabilities"], list):
        raise ValueError("Originalfunktions-Prüfprogramm überschreitet seine Grenzen")
    paths = {path for page in inventory["pages"] for path in [page["path"], *page.get("additional_paths", [])]}
    cases = [validate_function_case(case, paths) for case in value["cases"]]
    identifiers = {case["id"] for case in cases}
    if len(cases) != len(identifiers):
        repeated = [identifier for identifier, count in Counter(case["id"] for case in cases).items() if count > 1]
        raise ValueError("Browser-Funktionsfälle besitzen doppelte Kennungen: " + ", ".join(repeated[:8]))
    required = {entry["id"]: entry for page in inventory["pages"] for entry in page["capabilities"]}
    case_paths = {case["id"]: case["path"] for case in cases}
    required_paths = required_case_paths(inventory)
    recorded, referenced = set(), set()
    for entry in value["capabilities"]:
        if not isinstance(entry, dict) or set(entry) != {"id", "status", "reason", "case_ids"}:
            raise ValueError("Originalfunktion hat keine vollständige Prüfzuordnung")
        identifier, status = entry["id"], entry["status"]
        if not isinstance(identifier, str) or identifier not in required or identifier in recorded:
            raise ValueError("Originalfunktion fehlt im Inventar oder wurde mehrfach zugeordnet")
        if not isinstance(status, str) or status not in {"CASES_REQUIRED", "SUPPORT_ONLY", "UNSUPPORTED"}:
            raise ValueError("Originalfunktion hat keinen gültigen Prüfstatus")
        if not bounded_string(entry["reason"], 2000) or not isinstance(entry["case_ids"], list):
            raise ValueError("Originalfunktion benötigt eine konkrete begrenzte Begründung")
        selected = entry["case_ids"]
        if any(not isinstance(case, str) for case in selected):
            raise ValueError("Originalfunktion benötigt gültige Browserfall-Kennungen")
        unknown = [case for case in selected if case not in identifiers]
        if unknown or len(selected) != len(set(selected)):
            details = ", ".join(case[:64] for case in (unknown or selected)[:8])
            available = ", ".join(sorted(identifiers)[:8])
            raise ValueError(f"Originalfunktion {identifier}: fehlende oder doppelte Fallverweise [{details}]; vorhandene Fall-ids [{available}]")
        if status == "SUPPORT_ONLY" and required[identifier]["kind"] != "SCRIPT":
            raise ValueError("Bedienelemente und Formulare dürfen nicht als reine Bibliotheksunterstützung entfallen")
        if status == "SUPPORT_ONLY" and not bounded_string(required[identifier].get("source", {}).get("text"), 262144):
            raise ValueError("Nicht vorliegender Skriptcode darf nicht als geprüftes Unterstützungsskript gelten")
        if status == "CASES_REQUIRED" and not selected or status != "CASES_REQUIRED" and selected:
            raise ValueError("Originalfunktion besitzt keinen passenden ausführbaren Prüfnachweis")
        invalid = {case: case_paths[case] for case in selected if case_paths[case] not in required_paths[identifier]}
        if invalid:
            details = f"{identifier}; erlaubte Pfade={sorted(required_paths[identifier])}; abweichende Fallstarts={invalid}"
            raise ValueError("Originalfunktion muss auf ihrer eigenen Seite tatsächlich geprüft werden: " + details)
        recorded.add(identifier)
        referenced.update(selected)
    if recorded != set(required) or referenced != identifiers:
        raise ValueError("Originalfunktionen und ausführbare Browserfälle müssen vollständig zugeordnet sein")
    for page in inventory["pages"]:
        own = {
            "cases": [case for case in cases if case["path"] in {page["path"], *page.get("additional_paths", [])}],
            "capabilities": [entry for entry in value["capabilities"] if entry["id"] in {item["id"] for item in page["capabilities"]}],
        }
        requested_function_tours(own, page)
        requested_function_downloads(own, page)
        requested_function_forms(own, page)
        requested_function_maps(own, page)
        requested_function_catalogs(own, page)
        requested_function_collections(own, page)
    return value
