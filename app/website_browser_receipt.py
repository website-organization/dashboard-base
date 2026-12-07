import re
from datetime import UTC, datetime, timedelta

from app.function_result_protocol import function_result
from app.website_browser_download_proof import inspect_download_receipt
from app.website_browser_form_proof import inspect_form_receipt
from app.website_browser_gestures import inspect_gesture_receipt


def inspect_browser_receipt(proof, task, program, path, build_id, number, *, change_only=False):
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
        if not isinstance(view, dict) or not fields <= set(view) <= fields | {"downloads", "forms", "diagnostics"}:
            raise ValueError("Browseransicht benötigt vollständige aktuelle Belege")
        diagnostics = view.get("diagnostics", [])
        if not isinstance(diagnostics, list) or len(diagnostics) > 512:
            raise ValueError("Browserdiagnosen überschreiten ihren begrenzten Umfang")
        for diagnostic in diagnostics:
            if not isinstance(diagnostic, dict) or not {"code", "url", "message"} <= set(diagnostic) <= {"code", "url", "message", "status"}:
                raise ValueError("Browserdiagnose benötigt Fehlercode, URL und konkrete Ursache")
            if any(
                not isinstance(diagnostic[key], str) or len(diagnostic[key]) > limit
                for key, limit in (("code", 100), ("url", 4096), ("message", 8192))
            ):
                raise ValueError("Browserdiagnose enthält unzulässige Angaben")
            if "status" in diagnostic and (type(diagnostic["status"]) is not int or not 100 <= diagnostic["status"] <= 599):
                raise ValueError("Browserdiagnose benötigt einen gültigen HTTP-Status")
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
            fields = {"result", "image", "text", "viewport"}
            if not isinstance(entry, dict) or not fields <= set(entry) <= fields | {"gestures"}:
                raise ValueError("Browserfall benötigt Ergebnis, Bildbeleg und tatsächlichen Seitentext")
            identifier = entry["result"].get("id")
            if identifier not in expected_cases or identifier in recorded:
                raise ValueError("Browseransicht enthält einen fremden oder doppelten Fall")
            recorded.add(identifier)
            result = function_result(entry["result"], cases[identifier])
            if change_only or "gestures" in entry:
                inspect_gesture_receipt(entry, cases[identifier])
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
