import re

from app.function_catalog_protocol import validate_catalog_step
from app.function_collection_protocol import validate_collection_step
from app.function_download_protocol import validate_download_step
from app.function_form_protocol import validate_form_step
from app.function_interaction_values import validate_numeric_interaction
from app.function_step_kinds import step_kinds
from app.function_tour_protocol import validate_tour_step
from app.source_maps import map_frame_url


def bounded_string(value, maximum, empty=False):
    return isinstance(value, str) and (empty or bool(value.strip())) and len(value) <= maximum and "\x00" not in value


def validate_function_step(step):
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
    validators = {
        "tour": validate_tour_step,
        "download": validate_download_step,
        "form": validate_form_step,
        "catalog": validate_catalog_step,
        "locations": validate_collection_step,
    }
    if kind in validators:
        validators[kind](step["value"])
    if kind == "frame" and not map_frame_url(step["value"]):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./-]*\.html", step["value"]):
            raise ValueError("Browser-Einbettungsprüfung benötigt einen eigenen lokalen HTML-Seitenpfad")
        if len(step["value"]) > 150 or any(part in {"", ".", ".."} for part in step["value"].split("/")):
            raise ValueError("Browser-Einbettungsprüfung überschreitet den lokalen Seitenbereich")
    return step
