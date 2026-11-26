import hashlib
from io import BytesIO

from PIL import Image

from app.database import database
from app.models import WebsiteImageQuality
from app.panorama_snapshot import read_browser_snapshot_content
from app.presentation_assessment import assess_presentation, presentation_policy, validate_presentation_decision
from app.presentation_context import original_presentation_context, presentation_paths
from app.presentation_progress import presentation_progress
from app.presentation_proof import presentation_view
from app.presentation_storage import store_presentation_image
from app.source_function_inventory import inventory_digest
from app.website_validation import SiteValidationError


def presentation_identifier(identifier):
    return hashlib.sha256((identifier + ":presentation").encode()).hexdigest()[:32]


def attest_presentation_results(proof, current, build, page, checked_at, partial=False):
    paths = presentation_paths(build.review, page)
    if paths is None:
        return
    capture = {**current, "id": presentation_identifier(current["id"])}
    findings = []
    for view in proof["views"]:
        targets = view.get("presentation", [])
        selected = [target["path"] for target in targets] if partial else paths
        if not selected:
            continue
        for target in presentation_view(targets, selected):
            if "review" in target:
                raise ValueError("Browser darf keine eigene unabhängige Darstellungsfreigabe behaupten")
            bounded = {
                **target,
                "tiles": [{"top": tile["top"], "image": {key: tile["image"][key] for key in ["sha256", "bytes"]}} for tile in target["tiles"]],
            }
            context, original = original_presentation_context(build, page, view["width"], bounded)
            presentation_progress(build, page, view["width"], target["path"], "RUNNING", len(target["tiles"]))
            images, captures = [original], []
            for tile in target["tiles"]:
                content = read_browser_snapshot_content(capture, view["width"], tile["image"], checked_at)
                with Image.open(BytesIO(content)) as image:
                    if image.size != (view["width"], target["viewport_height"]):
                        raise ValueError("Darstellungsbild besitzt nicht seine tatsächliche angeforderte Messfläche")
                captures.append(store_presentation_image(build, context, tile, content))
                images.append(content)
            digest = inventory_digest(context)
            cached = database.session.get(WebsiteImageQuality, (build.customer_id, digest, presentation_policy))
            if cached:
                if cached.content is not None or cached.assessment.get("context") != context or cached.sha256 != inventory_digest(cached.assessment):
                    raise ValueError("Gesicherte visuelle Prüfung gehört nicht zu ihren tatsächlichen Eingaben")
                assessment = cached.assessment["review"]
            else:
                assessment = assess_presentation(context, images)
                value = {"context": context, "review": assessment}
                database.session.add(
                    WebsiteImageQuality(
                        customer_id=build.customer_id,
                        source_sha256=digest,
                        policy=presentation_policy,
                        assessment=value,
                        sha256=inventory_digest(value),
                    )
                )
                database.session.commit()
            target["review"] = {**assessment, "captures": captures}
            if not validate_presentation_decision(context, assessment):
                reason = "; ".join(assessment["assessment"]["findings"])
                presentation_progress(build, page, view["width"], target["path"], "FAILED", len(target["tiles"]), reason[:2000])
                code = "media-quality-failed" if not assessment["assessment"]["media_usable"] else "visual-review-failed"
                issue = {"path": target["path"], "code": code, "width": view["width"], "message": reason, "captures": captures}
                findings.append(issue)
                continue
            presentation_progress(build, page, view["width"], target["path"], "PASSED", len(target["tiles"]))
    if findings:
        raise SiteValidationError({"step": "browser", "issues": findings})
