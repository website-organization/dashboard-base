import math
from collections import OrderedDict

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteBuild
from app.panorama_authentic_reference import original_panorama_reference
from app.panorama_comparison import compare_panorama_image
from app.panorama_proof_contract import validate_panorama_structure
from app.panorama_snapshot import read_panorama_snapshot
from app.source_function_tours import source_function_tours


def original_field_of_view(hfov, mode, width, height):
    scale = 1 if mode == 1 else width / math.hypot(width, height) if mode == 2 else min(width / height, 4 / 3) if mode == 3 else width / height
    return math.degrees(2 * math.atan(math.tan(math.radians(hfov) / 2) / scale))


def panorama_image_bounds(image, scene, width, height):
    pose = image["pose"]
    fov = original_field_of_view(pose["hfov"], scene["fov_mode"], width, height)
    lower, upper = scene["camera"]["min"], scene["camera"]["max"]
    if not lower["fov"] - 0.4 <= fov <= upper["fov"] + 0.4 or not lower["tilt"] - 0.4 <= pose["pitch"] <= upper["tilt"] + 0.4:
        raise ValueError("Rundgangsbild bewahrt die Originalgrenzen für Bildwinkel und Neigung nicht")
    if upper["pan"] - lower["pan"] < 360 and not any(lower["pan"] - 0.4 <= -pose["yaw"] + offset <= upper["pan"] + 0.4 for offset in [-360, 0, 360]):
        raise ValueError("Rundgangsbild überschreitet die ursprüngliche Blickrichtung")
    if image["phase"] == "overview":
        start = scene["camera"]["start"]
        yaw_difference = ((pose["yaw"] + start["pan"] + 180) % 360) - 180
        if abs(yaw_difference) > 0.4 or abs(pose["pitch"] - start["tilt"]) > 0.4 or abs(fov - start["fov"]) > 0.4:
            raise ValueError("Rundgangsbild beginnt nicht mit der ursprünglichen Kameraeinstellung")
    if image["phase"] in {"zoom-min", "zoom-max"}:
        limit = lower if image["phase"] == "zoom-min" else upper
        if abs(fov - limit["fov"]) > 0.4:
            raise ValueError("Tatsächliches Rundgangsbild bewahrt die ursprünglichen Zoomgrenzen nicht")


def attest_panorama_results(proof, current, build_id, plan, page, checked_at):
    build = database.session.get(WebsiteBuild, build_id)
    contracts = source_function_tours(build.review, plan, page)
    if not contracts:
        return
    specifications = {entry["id"]: entry for entry in contracts}
    originals = {entry["id"]: entry["source"] for entry in page["capabilities"] if entry["kind"] == "PANORAMA"}
    used, faces = set(), OrderedDict()
    total = 0
    for view in proof["views"]:
        for value in view["panoramas"]:
            tour = specifications[value["id"]]
            validate_panorama_structure(value, tour)
            scenes = {scene["url"]: scene for scene in originals[value["id"]]["scenes"]}
            for image in value["images"]:
                if image["file"] in used:
                    raise ValueError("Ein Rundgangsbild darf nicht für mehrere Prüfschritte wiederverwendet werden")
                used.add(image["file"])
                total += image["bytes"]
                if len(used) > 256 or total > 24 * 1024 * 1024:
                    raise ValueError("Rundgangsbildnachweis überschreitet die begrenzte Auftragsgröße")
                actual = read_panorama_snapshot(current, view["width"], image, checked_at)
                scene = scenes[image["scene"]]
                panorama_image_bounds(image, scene, actual.width, actual.height)
                key = image["scene"]
                if key not in faces:
                    try:
                        faces[key] = original_panorama_reference(
                            build.customer_id, build.review.get("source", {}), scene, build.review["media_library"], maximum_size=512
                        )
                    except MediaUnavailable as error:
                        raise ValueError(str(error)) from error
                    if len(faces) > 4:
                        faces.popitem(last=False)
                faces.move_to_end(key)
                comparison = compare_panorama_image(actual, faces[key][0], image["pose"], faces[key][1])
                if comparison["status"] != "PASSED":
                    raise ValueError("Rundgangsansicht entspricht nicht den echten Originalbildern: " + image["phase"])
                image["comparison"] = {**comparison, "actual_width": actual.width, "actual_height": actual.height}
