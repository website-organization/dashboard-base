from collections import OrderedDict

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteBuild
from app.panorama_authentic_reference import original_panorama_reference
from app.panorama_bounds import original_field_of_view, panorama_image_bounds
from app.panorama_comparison import compare_panorama_image
from app.panorama_proof_contract import validate_panorama_structure
from app.panorama_rendered_quality import attest_panorama_media
from app.panorama_snapshot import read_panorama_snapshot
from app.pipeline_failure_types import external_failure, round_failures
from app.source_function_tours import source_function_tours
from app.website_validation import SiteValidationError


def attest_panorama_results(proof, current, build_id, plan, page, checked_at):
    build = database.session.get(WebsiteBuild, build_id)
    contracts = source_function_tours(build.review, plan, page)
    if not contracts:
        return
    specifications = {entry["id"]: entry for entry in contracts}
    originals = {entry["id"]: entry["source"] for entry in page["capabilities"] if entry["kind"] == "PANORAMA"}
    used, faces = set(), OrderedDict()
    findings = []
    total = 0
    for view in proof["views"]:
        for value in view.get("panoramas", []):
            try:
                tour = specifications[value["id"]]
                validate_panorama_structure(value, tour)
            except (ValueError, KeyError, TypeError) as error:
                findings.append({"path": page["path"], "code": "panorama-proof-invalid", "message": str(error)[:2000]})
                continue
            scenes = {scene["url"]: scene for scene in originals[value["id"]]["scenes"]}
            for image in value["images"]:
                try:
                    if image["file"] in used:
                        raise ValueError("Ein Rundgangsbild darf nicht für mehrere Prüfschritte wiederverwendet werden")
                    used.add(image["file"])
                    total += image["bytes"]
                    if len(used) > 256 or total > 24 * 1024 * 1024:
                        raise ValueError("Rundgangsbildnachweis überschreitet die begrenzte Auftragsgröße")
                    actual = read_panorama_snapshot(current, view["width"], image, checked_at)
                    scene = scenes[image["scene"]]
                    panorama_image_bounds(image, scene, actual.width, actual.height)
                    if image["phase"] in {"zoom-min", "zoom-max"}:
                        index = next(index for index, entry in enumerate(tour["scenes"]) if entry["url"] == image["scene"])
                        name = "minimum" if image["phase"] == "zoom-min" else "maximum"
                        measured = original_field_of_view(image["pose"]["hfov"], scene["fov_mode"], actual.width, actual.height)
                        if abs(float(value["controls"][str(index) + ":" + name]) - measured) > 0.3:
                            raise ValueError("Gemeldeter Rundgangszoom widerspricht seiner tatsächlich geprüften Bildgeometrie")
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
                        issue = {
                            "path": page["path"],
                            "code": "media-quality-original-mismatch",
                            "width": view["width"],
                            "scene": image["scene"],
                            "phase": image["phase"],
                            "message": "Gerenderte Ansicht weicht von den Originalbildern ab",
                        }
                        findings.append(issue)
                    image["comparison"] = {**comparison, "actual_width": actual.width, "actual_height": actual.height}
                except round_failures as error:
                    findings.append(
                        {
                            "path": page["path"],
                            "code": "panorama-image-unavailable",
                            "message": str(error)[:2000],
                            "external": external_failure(error),
                        }
                    )
    if "pipeline" in build.review:
        try:
            attest_panorama_media(proof, current, build, page, checked_at)
        except SiteValidationError as error:
            findings.extend(error.feedback["issues"])
    if findings:
        raise SiteValidationError({"step": "media_quality", "issues": findings})
