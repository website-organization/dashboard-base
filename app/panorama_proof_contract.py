import math
import re

from app.panorama_bounds import original_field_of_view, panorama_image_bounds
from app.panorama_loading_contract import validate_panorama_loading_proof


def expected_panorama_images(tour):
    phases = ["overview", "pointer", *("direction-" + str(index) for index in range(5)), "zoom-min", "zoom-max", "keyboard", "wheel"]
    result = [(scene["url"], phase) for scene in tour["scenes"] for phase in phases]
    result.extend(
        (hotspot["scene"], "transition-" + str(index))
        for index, hotspot in enumerate(hotspot for scene in tour["scenes"] for hotspot in scene["hotspots"])
    )
    return result


def finite_panorama_value(value):
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("Rundgangsnachweis besitzt keinen begrenzten Messwert")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("Rundgangsnachweis besitzt keinen numerischen Messwert") from None
    if not math.isfinite(number):
        raise ValueError("Rundgangsnachweis benötigt endliche Messwerte")
    return number


def validate_panorama_pose(pose):
    if not isinstance(pose, dict) or set(pose) != {"yaw", "pitch", "hfov"}:
        raise ValueError("Rundgangsbild besitzt keine vollständige Kameraposition")
    if any(type(value) not in {int, float} or not math.isfinite(value) for value in pose.values()):
        raise ValueError("Rundgangsbild besitzt keine endlichen Kamerawerte")
    if not (-180 <= pose["yaw"] <= 180 and -90 <= pose["pitch"] <= 90 and 1 <= pose["hfov"] < 180):
        raise ValueError("Rundgangsbild überschreitet die Kameragrenzen")


def validate_panorama_structure(value, tour, attested=False):
    fields = {
        "id",
        "case_id",
        "source_sha256",
        "contract_sha256",
        "scenes",
        "transitions",
        "controls",
        "navigation",
        "information",
        "provenance",
        "images",
    }
    if "loading" in tour:
        fields.add("loading")
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Vollständiger eigener Rundgangsnachweis fehlt")
    validate_panorama_loading_proof(value.get("loading"), tour)
    if any(value[key] != tour[key] for key in ["id", "case_id", "source_sha256", "contract_sha256"]):
        raise ValueError("Rundgangsnachweis gehört nicht zur aktuellen Originalfunktion")
    if value["scenes"] != [scene["url"] for scene in tour["scenes"]]:
        raise ValueError("Rundgangsnachweis enthält fehlende, fremde oder doppelte Räume")
    expected_transitions = [(scene["url"], index, hotspot["scene"]) for scene in tour["scenes"] for index, hotspot in enumerate(scene["hotspots"])]
    transitions = value["transitions"]
    if not isinstance(transitions, list) or len(transitions) != len(expected_transitions):
        raise ValueError("Rundgangsnachweis enthält nicht alle ursprünglichen Übergänge")
    for actual, (scene, index, target) in zip(transitions, expected_transitions, strict=True):
        if (
            not isinstance(actual, dict)
            or set(actual) != {"scene", "index", "target", "interaction"}
            or type(actual["index"]) is not int
            or (actual["scene"], actual["index"], actual["target"]) != (scene, index, target)
            or actual["interaction"] not in {"pointer", "keyboard"}
        ):
            raise ValueError("Rundgangsübergang wurde nicht eindeutig bedient")
    controls = value["controls"]
    expected_controls = {
        str(index) + ":" + name for index in range(len(tour["scenes"])) for name in ["minimum", "maximum", "pointer", "keyboard", "wheel"]
    }
    if not isinstance(controls, dict) or set(controls) != expected_controls | {"fullscreen"} or controls["fullscreen"] != "PASSED":
        raise ValueError("Rundgangsbedienung oder Vollbild ist nicht vollständig nachgewiesen")
    for index, scene in enumerate(tour["scenes"]):
        for name, lock in [("pointer", "lockedmouse"), ("keyboard", "lockedkeyboard"), ("wheel", "lockedwheel")]:
            if controls[str(index) + ":" + name] != ("LOCKED" if scene["control"].get(lock) == "1" else "PASSED"):
                raise ValueError("Rundgangsbedienung widerspricht dem Originalvertrag")
        for name, limit in [("minimum", "min"), ("maximum", "max")]:
            measured = finite_panorama_value(controls[str(index) + ":" + name])
            lower, upper = scene["camera"]["min"], scene["camera"]["max"]
            constrained = upper["pan"] - lower["pan"] < 180 or upper["tilt"] - lower["tilt"] < 180
            valid = 0 < measured <= upper["fov"] + 0.3 if constrained else abs(measured - scene["camera"][limit]["fov"]) <= 0.3
            if not valid:
                raise ValueError("Rundgangszoom bewahrt die Originalgrenzen nicht")
    navigation = [link["url"] for link in tour["navigation"] if link["scene"] is None]
    if value["navigation"] != navigation:
        raise ValueError("Ursprüngliche externe Rundgangsnavigation wurde nicht nachgewiesen")
    information = "PASSED" if any(tour["information"][key] for key in ["texts", "images", "links"]) else "NOT_REQUIRED"
    if value["information"] != information:
        raise ValueError("Ursprüngliche Rundgangsinformationen sind nicht vollständig bestätigt")
    provenance = "PASSED" if any(tour["provenance"][key] for key in ["texts", "links"]) else "NOT_REQUIRED"
    if value["provenance"] != provenance:
        raise ValueError("Ursprünglicher Rundgangs-Herkunftsdialog ist nicht vollständig bestätigt")
    images = value["images"]
    required = expected_panorama_images(tour)
    if not isinstance(images, list) or len(images) != len(required):
        raise ValueError("Rundgangsnachweis enthält nicht alle erforderlichen echten Bildansichten")
    image_fields = {"scene", "phase", "pose", "file", "sha256", "bytes"} | ({"comparison"} if attested else set())
    for image, expected in zip(images, required, strict=True):
        if not isinstance(image, dict) or set(image) != image_fields or (image["scene"], image["phase"]) != expected:
            raise ValueError("Rundgangsbild gehört nicht zur erforderlichen Szene und Prüfetappe")
        if not isinstance(image["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", image["sha256"]):
            raise ValueError("Rundgangsbild besitzt keinen eindeutigen Inhalt")
        if type(image["bytes"]) is not int or not 0 < image["bytes"] <= 1048576:
            raise ValueError("Rundgangsbild überschreitet die Dateigrenze")
        validate_panorama_pose(image["pose"])
        if attested:
            comparison = image["comparison"]
            fields = {"policy", "status", "psnr", "width", "actual_width", "actual_height"}
            if (
                not isinstance(comparison, dict)
                or set(comparison) not in [fields, fields | {"media_quality"}]
                or type(comparison["policy"]) is not int
                or comparison["policy"] != 1
            ):
                raise ValueError("Unabhängiger Rundgangsbildvergleich fehlt")
            if comparison["status"] != "PASSED" or comparison["width"] != 160 or type(comparison["width"]) is not int:
                raise ValueError("Unabhängiger Rundgangsbildvergleich ist nicht bestanden")
            if type(comparison["psnr"]) not in {int, float} or not math.isfinite(comparison["psnr"]) or not 28 <= comparison["psnr"] <= 99:
                raise ValueError("Rundgangsbild stimmt nicht ausreichend mit dem Original überein")
            if any(type(comparison[key]) is not int or not 64 <= comparison[key] <= 4096 for key in ["actual_width", "actual_height"]):
                raise ValueError("Rundgangsbildvergleich besitzt keine gültige tatsächliche Messfläche")
            scene_index, scene = next((index, scene) for index, scene in enumerate(tour["scenes"]) if scene["url"] == image["scene"])
            width, height = comparison["actual_width"], comparison["actual_height"]
            panorama_image_bounds(image, scene, width, height)
            if image["phase"] in {"zoom-min", "zoom-max"}:
                name = "minimum" if image["phase"] == "zoom-min" else "maximum"
                actual_fov = original_field_of_view(image["pose"]["hfov"], scene["fov_mode"], width, height)
                if abs(finite_panorama_value(controls[str(scene_index) + ":" + name]) - actual_fov) > 0.3:
                    raise ValueError("Gemeldeter Rundgangszoom widerspricht der tatsächlich unabhängig geprüften Bildgeometrie")
    return value
