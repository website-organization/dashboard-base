import re
from datetime import UTC, datetime, timedelta

from app.function_result_protocol import function_result
from app.website_browser_download_proof import inspect_download_receipt
from app.website_browser_form_proof import inspect_form_receipt


def inspect_browser_receipt(proof, task, program, path, build_id, number):
    fields = {"id", "build_id", "round", "path", "checked_at", "status", "views", "error"}
    if not isinstance(proof, dict) or set(proof) != fields:
        raise ValueError("Vollständiger Browsernachweis der aktuellen Vorschauseite fehlt")
    expected = {"id": task["id"], "build_id": build_id, "round": number, "path": path}
    if any(proof[key] != value for key, value in expected.items()) or type(proof["build_id"]) is not int or type(proof["round"]) is not int:
        raise ValueError("Browsernachweis gehört nicht zur aktuellen Vorschauseite und Schleife")
    checked = datetime.fromisoformat(proof["checked_at"])
    expires = datetime.fromisoformat(task["expires_at"])
    if not checked.tzinfo or not expires - timedelta(minutes=15) <= checked <= min(expires, datetime.now(UTC) + timedelta(seconds=5)):
        raise ValueError("Browsernachweis gehört nicht zur aktuellen Auftragslaufzeit")
    if proof["status"] not in {"PASSED", "FAILED"}:
        raise ValueError("Browsernachweis benötigt einen eindeutigen Abschluss")
    if proof["status"] == "PASSED" and proof["error"] is not None:
        raise ValueError("Erfolgreicher Browsernachweis enthält einen Fehler")
    if proof["status"] == "FAILED" and (not isinstance(proof["error"], str) or not re.fullmatch(r"INSPECTION_[A-Z_]{1,60}", proof["error"])):
        raise ValueError("Fehlgeschlagener Browsernachweis benötigt einen konkreten Fehler")
    if not isinstance(proof["views"], list) or len(proof["views"]) > 2:
        raise ValueError("Browsernachweis enthält fremde Ansichten")
    cases = {entry["id"]: entry for entry in program["cases"]}
    widths, downloaded = set(), set()
    for view in proof["views"]:
        fields = {"width", "presentation", "cases", "errors"}
        if not isinstance(view, dict) or not fields <= set(view) <= fields | {"downloads", "forms"}:
            raise ValueError("Browseransicht benötigt vollständige aktuelle Belege")
        width = view["width"]
        if type(width) is not int or width not in {1440, 390} or width in widths:
            raise ValueError("Browseransicht hat eine fremde oder doppelte Breite")
        widths.add(width)
        inspect_download_receipt(view, program, proof["status"] == "PASSED", downloaded)
        inspect_form_receipt(view, program, proof["status"] == "PASSED")
        expected_cases = {identifier for identifier, case in cases.items() if width in case["widths"]}
        if not isinstance(view["errors"], list) or any(not isinstance(error, str) for error in view["errors"]):
            raise ValueError("Browseransicht benötigt nachvollziehbare Fehlerangaben")
        if not isinstance(view["cases"], list):
            raise ValueError("Browseransicht benötigt ihre ausgeführten Fälle")
        recorded = set()
        for entry in view["cases"]:
            if not isinstance(entry, dict) or set(entry) != {"result", "image", "text", "viewport"}:
                raise ValueError("Browserfall benötigt Ergebnis, Bildbeleg und tatsächlichen Seitentext")
            identifier = entry["result"].get("id")
            if identifier not in expected_cases or identifier in recorded:
                raise ValueError("Browseransicht enthält einen fremden oder doppelten Fall")
            recorded.add(identifier)
            result = function_result(entry["result"], cases[identifier])
            if not isinstance(entry["text"], str) or len(entry["text"]) > 128000:
                raise ValueError("Browserfall besitzt keinen begrenzten tatsächlichen Seitentext")
            viewport = entry["viewport"]
            if viewport is not None and (
                not isinstance(viewport, dict)
                or set(viewport) != {"width", "height"}
                or type(viewport["width"]) is not int
                or type(viewport["height"]) is not int
                or not 320 <= viewport["width"] <= 1920
                or not 320 <= viewport["height"] <= 1440
            ):
                raise ValueError("Browserfall besitzt keine gültige tatsächliche Messfläche")
            if proof["status"] == "PASSED" and (result["status"] != "PASSED" or not entry["image"] or not viewport):
                raise ValueError("Erfolgreiche Vorschauprüfung benötigt sämtliche Schritte und Bildbelege")
        if proof["status"] == "PASSED" and (recorded != expected_cases or view["errors"] or not view["presentation"]):
            raise ValueError("Erfolgreiche Vorschauprüfung benötigt sämtliche Fälle und vollständige Seitenbilder")
    if proof["status"] == "PASSED" and widths != {1440, 390}:
        raise ValueError("Erfolgreiche Vorschauprüfung benötigt Desktop- und Mobilbelege")
    return checked
