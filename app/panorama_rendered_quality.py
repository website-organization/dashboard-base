from app.database import database
from app.models import WebsiteImageQuality
from app.panorama_authentic_reference import original_panorama_reference
from app.panorama_snapshot import read_browser_snapshot_content
from app.pipeline_check_collection import collect_check, require_no_findings
from app.rendered_media_quality import assess_rendered_media, quality_passed, quality_program, reference_sheet, rendered_media_policy
from app.source_function_inventory import inventory_digest
from app.website_validation import SiteValidationError


def attest_panorama_media(proof, current, build, page, checked_at):
    source = build.review["source"]
    original = source["pages"][page["source_page"]]
    scenes = {scene["url"]: scene for tour in original.get("panoramas", []) for scene in tour["scenes"]}
    references, findings = {}, []
    for view in proof["views"]:
        for tour in view.get("panoramas", []):
            pending = {}
            for image in tour["images"]:
                pending.setdefault(image["scene"], []).append(image)
            for scene_url, images in pending.items():

                def assess_scene(scene_url=scene_url, images=images, view=view):
                    if scene_url not in references:
                        faces, _ = original_panorama_reference(build.customer_id, source, scenes[scene_url], build.review["media_library"], 1024)
                        references[scene_url] = reference_sheet(faces)
                    for first in range(0, len(images), 7):
                        batch = images[first : first + 7]
                        available, captures = [], []
                        for image in batch:
                            content = collect_check(
                                "panorama_capture",
                                page["path"],
                                lambda image=image: read_browser_snapshot_content(current, view["width"], image, checked_at),
                                findings,
                            )
                            if content is not None:
                                available.append(image)
                                captures.append(content)
                        if not captures:
                            continue
                        context = {
                            "publication": build.review["function_execution"]["identity"],
                            "source_sha256": inventory_digest(source),
                            "scene_sha256": inventory_digest(scenes[scene_url]),
                            "source_page": page["source_page"],
                            "path": page["path"],
                            "width": view["width"],
                            "scene": scene_url,
                            "images": [{key: image[key] for key in ("scene", "phase", "pose", "sha256")} for image in available],
                        }
                        receipt = collect_check(
                            "panorama_media",
                            page["path"],
                            lambda context=context, captures=captures: assess_rendered_media(build, context, [references[scene_url], *captures]),
                            findings,
                        )
                        if receipt is None:
                            continue
                        for image in available:
                            if "comparison" in image:
                                image["comparison"]["media_quality"] = receipt

                collect_check("panorama_scene", page["path"], assess_scene, findings)
    if findings:
        raise SiteValidationError({"step": "media_quality", "issues": findings})


def validate_panorama_media(review, customer_id, page, views):
    source = review["source"]
    scenes = {scene["url"]: scene for tour in source["pages"][page["source_page"]].get("panoramas", []) for scene in tour["scenes"]}
    count, findings = 0, []
    for view in views:
        for tour in view.get("panoramas", []):
            for image in tour["images"]:
                try:
                    receipt = image["comparison"].get("media_quality", {})
                    if receipt.get("policy") != rendered_media_policy:
                        raise ValueError("Gerenderte Panoramaansicht besitzt keinen aktuellen Medienqualitätsnachweis")
                    row = database.session.get(WebsiteImageQuality, (customer_id, receipt.get("input_sha256"), rendered_media_policy))
                    if row is None or row.content is not None or row.sha256 != inventory_digest(row.assessment):
                        raise ValueError("Gesicherter Medienqualitätsnachweis fehlt oder wurde verändert")
                    context, assessment = row.assessment["context"], row.assessment["review"]
                    expected = {
                        "publication": review["function_execution"]["identity"],
                        "source_sha256": inventory_digest(source),
                        "scene_sha256": inventory_digest(scenes[image["scene"]]),
                        "source_page": page["source_page"],
                        "path": page["path"],
                        "width": view["width"],
                        "scene": image["scene"],
                        "program_sha256": quality_program(),
                    }
                    if any(context.get(key) != value for key, value in expected.items()) or inventory_digest(context) != receipt.get("input_sha256"):
                        raise ValueError("Medienqualitätsnachweis gehört zu einer anderen Darstellung oder Prüfversion")
                    captured = {key: image[key] for key in ("scene", "phase", "pose", "sha256")}
                    if captured not in context["images"] or receipt.get("assessment_sha256") != inventory_digest(assessment):
                        raise ValueError("Medienqualitätsnachweis enthält nicht die tatsächlich geprüfte Browseransicht")
                    if not quality_passed(assessment):
                        raise ValueError("Gerenderte Panoramaansicht hat ihre Medienqualitätsprüfung nicht bestanden")

                except (ValueError, KeyError, TypeError, OSError) as error:
                    findings.append(
                        {
                            "path": page["path"],
                            "code": "panorama-media-invalid",
                            "message": str(error)[:4000],
                            "scene": image.get("scene"),
                            "width": view["width"],
                        }
                    )
                else:
                    count += 1
    require_no_findings("media_quality", findings)
    return count
