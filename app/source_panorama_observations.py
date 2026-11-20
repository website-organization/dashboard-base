import math

panorama_observation_policy = 1


def validate_original_panorama_observation(value, width):
    if not isinstance(value, dict) or set(value) != {"policy", "provider", "events", "limits", "about"}:
        raise ValueError("Original-Panorama benötigt seine vollständige tatsächliche Bedienungsaufnahme")
    if type(value["policy"]) is not int or value["policy"] != panorama_observation_policy or value["provider"] != "PANO2VR":
        raise ValueError("Original-Panorama besitzt keinen unterstützten aktuellen Bedienungsnachweis")
    inputs = (
        ["PINCH_START", "PINCH_SPREAD", "ONE_FINGER_REMAINS", "ONE_FINGER_HELD_AFTER_DELAY", "ALL_FINGERS_RELEASED"]
        if width == 390
        else ["DRAG_HELD", "DRAG_HELD_AFTER_DELAY", "DRAG_RELEASED"]
    )
    phases = ["LOADED", "AUTOROTATION", *inputs, "AUTOROTATION_RESTART", "KEYBOARD_BEFORE", "KEYBOARD_RIGHT", "WHEEL_BEFORE", "WHEEL_POSITIVE"]
    events = value["events"]
    if not isinstance(events, list) or len(events) != len(phases):
        raise ValueError("Original-Panorama hat nicht sämtliche vorgesehenen tatsächlichen Eingabezustände erfasst")
    previous = 0
    for event, phase in zip(events, phases, strict=True):
        if not isinstance(event, dict) or set(event) != {"phase", "at", "camera"} or event["phase"] != phase:
            raise ValueError("Original-Panorama besitzt eine widersprüchliche Eingabe-Reihenfolge")
        if type(event["at"]) is not int or not previous <= event["at"] <= 10**14:
            raise ValueError("Original-Panorama benötigt tatsächliche aufeinanderfolgende Aufnahmezeitpunkte")
        validate_original_camera(event["camera"])
        previous = event["at"]
    held = "ONE_FINGER_REMAINS" if width == 390 else "DRAG_HELD"
    waited = "ONE_FINGER_HELD_AFTER_DELAY" if width == 390 else "DRAG_HELD_AFTER_DELAY"
    times = {event["phase"]: event["at"] for event in events}
    if times[waited] - times[held] < 5000 or times["AUTOROTATION_RESTART"] - times[inputs[-1]] < 5000:
        raise ValueError("Original-Panorama hat Halten und Wiederanlauf nicht tatsächlich über die Beobachtungsdauer erfasst")
    limits = value["limits"]
    expected = [(fov, tilt) for fov in [1, 179] for tilt in [-89, 89]]
    if not isinstance(limits, list) or len(limits) != len(expected):
        raise ValueError("Original-Panorama besitzt keine vollständigen beobachteten Bildwinkelgrenzen")
    for entry, (fov, tilt) in zip(limits, expected, strict=True):
        if not isinstance(entry, dict) or set(entry) != {"requested_fov", "requested_tilt", "camera"}:
            raise ValueError("Original-Panorama besitzt keine vollständig zugeordnete Grenzansicht")
        if (
            any(type(entry[key]) is not int for key in ["requested_fov", "requested_tilt"])
            or entry["requested_fov"] != fov
            or entry["requested_tilt"] != tilt
        ):
            raise ValueError("Original-Panorama besitzt andere angeforderte Grenzansichten")
        validate_original_camera(entry["camera"])
    about = value["about"]
    if about is not None:
        if not isinstance(about, dict) or set(about) != {"text", "links"} or not isinstance(about["text"], str) or len(about["text"]) > 8192:
            raise ValueError("Original-Panorama benötigt begrenzte tatsächliche Herkunftsinformationen")
        if not isinstance(about["links"], list) or len(about["links"]) > 32:
            raise ValueError("Original-Panorama enthält zu viele Herkunftslinks")
        for link in about["links"]:
            if (
                not isinstance(link, dict)
                or set(link) != {"text", "url"}
                or any(not isinstance(text, str) or len(text) > 4096 for text in link.values())
            ):
                raise ValueError("Original-Panorama besitzt einen ungültigen beobachteten Herkunftslink")
    return value


def validate_original_camera(value):
    if not isinstance(value, dict) or set(value) != {"pan", "tilt", "fov"}:
        raise ValueError("Original-Panorama benötigt die tatsächliche vollständige Kameraansicht")
    if any(type(number) not in {int, float} or not math.isfinite(number) for number in value.values()):
        raise ValueError("Original-Panorama besitzt keine endlichen tatsächlichen Kamerawerte")
    if abs(value["pan"]) > 36000 or abs(value["tilt"]) > 90 or not 0 < value["fov"] < 180:
        raise ValueError("Original-Panorama besitzt ungültige tatsächliche Kameragrenzen")


def refresh_panorama_observation_pages(state, source):
    outdated = [
        str(index)
        for index, page in enumerate(source["pages"])
        if page.get("panoramas") and str(index) in state["pages"] and state["pages"][str(index)].get("panorama_policy") != panorama_observation_policy
    ]
    if outdated:
        for key in outdated:
            state["pages"].pop(key)
            state["attempts"].pop(key, None)
        state.pop("complete", None)
        state.pop("original_inventory_approved", None)
    return outdated
