from pathlib import PurePosixPath
from sqlalchemy import select
import hashlib
import re

from app.database import database
from app.function_shared_requirements import shared_page_requirements
from app.models import WebsiteOriginalView
from app.presentation_assessment import presentation_program_sha256
from app.presentation_panorama_reference import panorama_presentation_reference
from app.rebuild_plan_evidence import recorded_scope_plan
from app.source_function_inventory import inventory_digest
from app.source_information_scope import source_information_scope


def presentation_paths(review, page):
    policy = review.get("source_presentation_policy")
    if policy is None:
        return None
    if type(policy) is not int or policy != 1:
        raise ValueError("Darstellungsprüfung besitzt keine gültige Prüfversion")
    if review.get("update_plan"):
        return [page["path"], *page.get("additional_paths", [])]
    stem = re.escape(str(PurePosixPath(page["path"]).with_suffix("")))
    sections = [
        entry["path"]
        for entry in review.get("response", {}).get("files", [])
        if re.fullmatch(stem + r"-(?:part|abschnitt)-[1-9][0-9]*\.html", entry["path"])
    ]
    panoramas = [
        "source-panorama-" + entry["source_sha256"][:16] + "/information.html"
        for entry in review.get("panorama_bindings", [])
        if entry.get("source_page") == page["source_page"] and isinstance(entry.get("source_sha256"), str)
    ]
    paths = list(dict.fromkeys([page["path"], *sections, *panoramas, *page.get("additional_paths", [])]))
    if len(paths) > 32 or len(set(paths)) != len(paths):
        raise ValueError("Darstellungsprüfung benötigt begrenzte eindeutige eigene Zielseiten")
    return paths


def original_presentation_context(build, page, width, target):
    review = build.review
    if build.update_request_id:
        from app.update_presentation_context import update_presentation_context

        return update_presentation_context(build, page, width, target)
    source_sha256 = inventory_digest(review["source"])
    rows = database.session.scalars(
        select(WebsiteOriginalView)
        .where(
            WebsiteOriginalView.build_id == build.id,
            WebsiteOriginalView.source_sha256 == source_sha256,
            WebsiteOriginalView.page_index == page["source_page"],
        )
        .order_by(WebsiteOriginalView.width.desc())
    ).all()
    summary = review["original_audit"]["pages"][str(page["source_page"])]
    if [row.width for row in rows] != [1440, 390] or inventory_digest([row.proof for row in rows]) != summary["evidence_sha256"]:
        raise ValueError("Visuelle Endprüfung benötigt die vollständig gebundenen eigenen Originalansichten")
    original = next(row for row in rows if row.width == width)
    if hashlib.sha256(original.screenshot).hexdigest() != original.screenshot_sha256:
        raise ValueError("Originalansicht der visuellen Endprüfung wurde verändert")
    plan = recorded_scope_plan(build, review["rebuild_plan"], str(page["source_page"]))
    shared = recorded_scope_plan(build, review["rebuild_plan"], "global")
    if any(record is None or record["status"] not in {"READY", "PLANNED"} for record in (plan, shared)):
        raise ValueError("Visuelle Endprüfung benötigt die gespeicherten Seiten- und Gesamtpläne")
    publication = review["function_execution"]["identity"]
    context = {
        "policy": 1,
        "assessment_program_sha256": presentation_program_sha256(),
        "source_sha256": source_sha256,
        "publication": publication,
        "source_page": page["source_page"],
        "width": width,
        "original_screenshot_sha256": original.screenshot_sha256,
        "rebuild_record_sha256": inventory_digest(plan),
        "rebuild_plan": plan["plan"],
        "website_rebuild_record_sha256": inventory_digest(shared_page_requirements(review)),
        "website_rebuild_plan": shared_page_requirements(review),
        "target": target,
        "sibling_paths": presentation_paths(review, page),
        "media_quality": {"step": 5, "original_media": source_information_scope(review, page)["media"]},
    }
    if supplementary := panorama_presentation_reference(review, page, target["path"]):
        context["original_panorama_reference"] = supplementary
    return context, original.screenshot
