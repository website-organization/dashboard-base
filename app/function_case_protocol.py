import re
from collections import Counter

from app.function_case_paths import required_case_paths
from app.function_catalog_protocol import requested_function_catalogs, validate_catalog_step
from app.function_collection_protocol import requested_function_collections, validate_collection_step
from app.function_download_protocol import requested_function_downloads, validate_download_step
from app.function_form_protocol import requested_function_forms, validate_form_step
from app.function_interaction_values import validate_numeric_interaction
from app.function_map_protocol import requested_function_maps
from app.function_step_kinds import assertions, step_kinds
from app.function_tour_protocol import requested_function_tours, validate_tour_step
from app.source_maps import map_frame_url

case_identifier_pattern = r"[a-z0-9][a-z0-9_-]{0,63}"


def bounded_string(value, maximum, empty=False):
    return isinstance(value, str) and (empty or bool(value.strip())) and len(value) <= maximum and "\x00" not in value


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
        if not isinstance(step, dict) or set(step) != {"kind", "selector", "value", "attribute"}:
            raise ValueError("Browser-Funktionsschritt ist unvollständig")
        kind = step["kind"]
        if not isinstance(kind, str) or kind not in step_kinds:
            raise ValueError("Browser-Funktionsschritt verwendet keine erlaubte Aktion oder Prüfung")
        if not bounded_string(step["selector"], 500, empty=kind in {"url", "resize"}) or not bounded_string(step["value"], 8000, empty=True):
            raise ValueError("Browser-Funktionsschritt überschreitet seine Eingabegrenzen")
        if ">>" in step["selector"]:
            raise ValueError("Browser-Funktionsschritt benötigt einen eigenen reinen CSS-Selektor")
        if not bounded_string(step["attribute"], 100, empty=True) or kind not in {"attribute", "range"} and step["attribute"]:
            raise ValueError("Attributprüfung ist nicht eindeutig begrenzt")
        if kind in {"attribute", "range"} and not re.fullmatch(r"[a-zA-Z_:][a-zA-Z0-9_.:-]*", step["attribute"]):
            raise ValueError("Browser-Attributprüfung benötigt einen gültigen Attributnamen")
        if kind == "count" and not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})", step["value"]):
            raise ValueError("Browser-Anzahl muss eine begrenzte nichtnegative ganze Zahl sein")
        if kind in {"text", "value", "url", "press"} and not step["value"]:
            raise ValueError("Browser-Prüfung benötigt ein konkretes Soll-Ergebnis")
        if kind == "press" and step["value"] not in {"Enter", "Space", "Tab", "Escape", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"}:
            raise ValueError("Browser-Tastendruck ist nicht freigegeben")
        if kind in {"url", "resize"} and step["selector"]:
            raise ValueError("Browser-URL-Prüfung und Ansichtsgröße benötigen keinen Elementselektor")
        validate_numeric_interaction(kind, step["value"])
        if kind == "tour":
            validate_tour_step(step["value"])
        if kind == "download":
            validate_download_step(step["value"])
        if kind == "form":
            validate_form_step(step["value"])
        if kind == "catalog":
            validate_catalog_step(step["value"])
        if kind == "locations":
            validate_collection_step(step["value"])
        if kind == "frame" and not map_frame_url(step["value"]) and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./-]*\.html", step["value"]):
            raise ValueError("Browser-Einbettungsprüfung benötigt einen eigenen lokalen HTML-Seitenpfad")
        if (
            kind == "frame"
            and not map_frame_url(step["value"])
            and (len(step["value"]) > 150 or any(part in {"", ".", ".."} for part in step["value"].split("/")))
        ):
            raise ValueError("Browser-Einbettungsprüfung überschreitet den lokalen Seitenbereich")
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
