import hashlib

from sqlalchemy import select

from app.database import database
from app.function_shared_requirements import shared_page_requirements
from app.models import WebsitePresentationView
from app.presentation_assessment import presentation_program_sha256
from app.source_function_inventory import inventory_digest


def update_presentation_context(build, page, width, target):
    review, plan = build.review, build.review["update_plan"]
    reference = plan["baseline_views"].get(str(width) + ":" + target["path"]) or plan["baseline_views"].get(str(width) + ":" + page["path"])
    if reference is None:
        raise ValueError("Gesicherte Ausgangsansicht des unveränderten Update-Ausgangsstands fehlt: " + page["path"])
    row = database.session.scalar(
        select(WebsitePresentationView).where(
            WebsitePresentationView.build_id == reference["build_id"],
            WebsitePresentationView.capture_sha256 == reference["capture_sha256"],
        )
    )
    if row is None or hashlib.sha256(row.screenshot).hexdigest() != reference["screenshot_sha256"]:
        raise ValueError("Gesicherte Ausgangsansicht des Updates fehlt oder wurde verändert")
    own = next(entry for entry in plan["pages"] if entry["path"] == page["path"])
    context = {
        "policy": 1,
        "assessment_program_sha256": presentation_program_sha256(),
        "source_sha256": inventory_digest(review["source"]),
        "publication": review["function_execution"]["identity"],
        "source_page": page["source_page"],
        "width": width,
        "original_screenshot_sha256": row.screenshot_sha256,
        "rebuild_record_sha256": inventory_digest(own),
        "rebuild_plan": own,
        "website_rebuild_record_sha256": inventory_digest(shared_page_requirements(review)),
        "website_rebuild_plan": shared_page_requirements(review),
        "target": target,
        "additional_page_plan": next((entry for entry in plan["pages"] if entry["path"] == target["path"]), None),
        "sibling_paths": [page["path"]],
        "update_request": plan["request"],
        "baseline": reference,
        "media_quality": {"step": 5, "original_media": review["source"]["pages"][page["source_page"]].get("media", [])},
    }
    return context, row.screenshot
