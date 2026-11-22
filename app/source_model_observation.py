import math
from io import BytesIO

from PIL import Image, ImageChops

from app.source_audit_receipt import audit_screenshot
from app.source_function_inventory import inventory_digest


def movement_fraction(first, second):
    pixels = ImageChops.difference(first, second).convert("L").histogram()
    return sum(pixels[8:]) / (first.width * first.height)


def camera_movement(readings):
    if not isinstance(readings, list) or len(readings) != 3:
        raise ValueError("Originalmodell benötigt Kamerabefunde zu jeder Bewegung")
    for row in readings:
        if not isinstance(row, dict) or set(row) != {"viewport", "direction", "distance"}:
            raise ValueError("Ungültiger Kamerabefund")
        if type(row["viewport"]) not in {float, int} or not 0 < row["viewport"] <= 20:
            raise ValueError("Ungültiger Browserzoom im Kamerabefund")
        if row["direction"] is None and row["distance"] is None:
            continue
        direction = row["direction"]
        if not isinstance(direction, list) or len(direction) != 3 or any(type(v) not in {int, float} or not math.isfinite(v) for v in direction):
            raise ValueError("Ungültige Blickrichtung")
        if abs(math.hypot(*direction) - 1) > 0.001 or type(row["distance"]) not in {float, int} or not 0 < row["distance"] < math.inf:
            raise ValueError("Ungültiger Kameraabstand")
    if any(abs(row["viewport"] - readings[0]["viewport"]) > 0.01 for row in readings):
        return False
    if all(row["distance"] is None for row in readings):
        return None
    if any(row["distance"] is None for row in readings):
        return False
    start, turned, zoomed = readings
    return math.dist(start["direction"], turned["direction"]) > 0.01 and abs(zoomed["distance"] / turned["distance"] - 1) > 0.01


def model_control_observation(view, document, documents, current, responses, checked_at, original):
    width = view["width"]
    raw = view.get("model")
    if raw is None:
        return {"width": width, "controls_confirmed": False, "reason": "MODEL_CONTROLS_NOT_OBSERVED"}
    fields = {"frames", "compositor", "camera", "bounds", "info", "links", "closed"}
    if not isinstance(raw, dict) or set(raw) != fields or raw["compositor"] != view["screenshot"]:
        raise ValueError("Originalmodell benötigt eindeutig gebundene Bedienbefunde")
    bounds = raw["bounds"]
    if not isinstance(bounds, list) or len(bounds) != 4 or any(type(v) not in {int, float} or not math.isfinite(v) for v in bounds):
        raise ValueError("Originalmodell benötigt seinen sichtbaren Browserausschnitt")
    x, y, w, h = bounds
    rect = (max(0, math.ceil(x)), max(0, math.ceil(y)), min(width, math.floor(x + w)), min(1000, math.floor(y + h)))
    if rect[2] - rect[0] < 64 or rect[3] - rect[1] < 64:
        return {"width": width, "controls_confirmed": False, "reason": "MODEL_OUTSIDE_VISIBLE_AREA"}
    frames = raw["frames"]
    if not isinstance(frames, list) or len(frames) != 5 or not isinstance(raw["info"], str) or len(raw["info"]) > 32000:
        raise ValueError("Originalmodell benötigt eine vollständige Aufnahmefolge und begrenzte Modellinformationen")
    if not isinstance(raw["links"], list) or len(raw["links"]) > 2048 or any(not isinstance(url, str) or len(url) > 4096 for url in raw["links"]):
        raise ValueError("Ungültige Navigationsbeobachtung am Originalmodell")
    if type(raw["closed"]) is not bool:
        raise ValueError("Ungültige Beobachtung zur Rückkehr zum Modell")
    samples = []
    for frame in frames:
        content = audit_screenshot(responses, current, width, frame, checked_at)
        with Image.open(BytesIO(content)) as image:
            samples.append(image.crop(rect))
    if len({frame["file"] for frame in frames}) != len(frames):
        raise ValueError("Originalmodell benötigt getrennte Aufnahmen seiner Bedienfolge")
    noise, rotation, residual, zoom = (movement_fraction(a, b) for a, b in zip(samples, samples[1:], strict=False))
    expected = document.get("model_information", {})
    lines = expected.get("infos", [])
    text = " ".join(raw["info"].split())
    lines_present = all(isinstance(line, str) and " ".join(line.split()) in text for line in lines)
    model_ids = {document.get("model_id"), *document.get("other_model_ids", [])}
    linked = [documents[url] for url in raw["links"] if url in documents]
    models = {item.get("model_id") for item in linked if item.get("model_language") == document.get("model_language")}
    catalogue = document["status"] == "ACTIVE_MODEL_DECLARED"
    navigation = not catalogue or (raw["closed"] and expected.get("name", "") in text and lines_present and model_ids <= models)
    camera = camera_movement(raw["camera"])
    with Image.open(BytesIO(original)) as screenshot:
        initial_difference = movement_fraction(screenshot.crop(rect), samples[0])
    moved = rotation > max(0.001, 2 * noise) and zoom > max(0.001, 2 * residual)
    return {
        "width": width,
        "camera_movement_confirmed": camera,
        "initial_compositor_difference": initial_difference,
        "controls_confirmed": initial_difference < 0.35 and camera is not False and moved and navigation,
        "rotation_changed_fraction": rotation,
        "zoom_changed_fraction": zoom,
        "idle_changed_fractions": [noise, residual],
        "model_information_visible": lines_present and bool(text),
        "model_navigation_confirmed": navigation if catalogue else None,
        "capture_sha256": inventory_digest([frame["sha256"] for frame in frames]),
    }
