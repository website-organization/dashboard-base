import math
import re

from app.function_step_kinds import interactions


def inspect_gesture_receipt(entry, case):
    gestures = entry.get("gestures", [])
    if not isinstance(gestures, list) or len(gestures) > 48:
        raise ValueError("Gestenprüfung benötigt begrenzte Vorher-/Nachher-Belege")
    actions = [(index, step) for index, step in enumerate(case["steps"]) if step["kind"] in interactions]
    completed = entry["result"]["completed_steps"]
    required = {number for number, (index, step) in enumerate(actions) if step["kind"] in {"drag", "wheel"} and index < completed}
    recorded = set()
    fields = {"action", "kind", "selector", "value", "input", "viewport", "region", "before", "after", "changed_ratio"}
    for gesture in gestures:
        if not isinstance(gesture, dict) or set(gesture) != fields:
            raise ValueError("Gestennachweis benötigt Aktion, Messfläche, Bildvergleich und beide Bildbelege")
        number = gesture["action"]
        if type(number) is not int or not 0 <= number < len(actions) or number in recorded:
            raise ValueError("Gestennachweis gehört nicht zu einer eindeutigen angeforderten Aktion")
        index, step = actions[number]
        if index > completed or gesture["kind"] not in {"drag", "wheel"} or any(gesture[key] != step[key] for key in ("kind", "selector", "value")):
            raise ValueError("Gestennachweis widerspricht dem ausgeführten Browserfall")
        recorded.add(number)
        viewport, region = gesture["viewport"], gesture["region"]
        if not isinstance(viewport, dict) or set(viewport) != {"width", "height"}:
            raise ValueError("Gestennachweis benötigt die tatsächliche Ansichtsgröße")
        if any(
            type(viewport[key]) is not int or not minimum <= viewport[key] <= maximum
            for key, minimum, maximum in (("width", 320, 1920), ("height", 320, 1440))
        ):
            raise ValueError("Gestennachweis überschreitet die Ansichtsgrenzen")
        if not isinstance(region, dict) or set(region) != {"x", "y", "width", "height"}:
            raise ValueError("Gestennachweis benötigt seinen sichtbaren Bildbereich")
        if any(type(value) not in {int, float} or not math.isfinite(value) or value < 0 for value in region.values()):
            raise ValueError("Gestennachweis enthält ungültige Bildkoordinaten")
        if any(region[size] < 32 or region[offset] + region[size] > viewport[size] + 1 for size, offset in (("width", "x"), ("height", "y"))):
            raise ValueError("Gestenmessfläche liegt außerhalb des sichtbaren Bildes")
        if gesture["input"] not in ({"wheel"} if step["kind"] == "wheel" else {"touch", "mouse"}):
            raise ValueError("Gestennachweis benötigt die tatsächlich verwendete Eingabeart")
        difference = gesture["changed_ratio"]
        if type(difference) not in {int, float} or not math.isfinite(difference) or not 0 <= difference <= 1:
            raise ValueError("Gestennachweis benötigt einen gültigen Bildvergleich")
        if index < completed and difference < 0.01:
            raise ValueError("Erfolgreiche Geste besitzt keine messbare sichtbare Wirkung")
        for key in ("before", "after"):
            image = gesture[key]
            if not isinstance(image, dict) or set(image) != {"file", "sha256", "bytes"}:
                raise ValueError("Gestennachweis benötigt vollständige Bildreferenzen")
            if not isinstance(image["file"], str) or not re.fullmatch(r"[a-f0-9]{32}-(?:390|1440)-[0-9]{6,9}\.jpg", image["file"]):
                raise ValueError("Gestenbild besitzt keinen gültigen Browserdateinamen")
            if not isinstance(image["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", image["sha256"]):
                raise ValueError("Gestenbild benötigt seine Prüfsumme")
            if type(image["bytes"]) is not int or not 0 < image["bytes"] <= 1048576:
                raise ValueError("Gestenbild überschreitet seine Dateigrenzen")
    if not required <= recorded:
        raise ValueError("Ausgeführte Gesten besitzen keine vollständigen Bildbelege")
