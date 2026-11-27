from sqlalchemy import select
from sqlalchemy.orm import defer

from app.database import database
from app.function_shared_requirements import shared_page_requirements
from app.models import WebsiteBuild, WebsiteImageQuality, WebsitePresentationView
from app.pipeline_check_collection import collect_check, require_no_findings
from app.presentation_assessment import presentation_policy, presentation_program_sha256, validate_presentation_decision
from app.presentation_context import presentation_paths
from app.source_function_inventory import inventory_digest


def validate_presentation_records(build_id, review, page, views):
    if presentation_paths(review, page) is None:
        return
    build = database.session.get(WebsiteBuild, build_id)
    if review.get("update_plan"):
        plans = {entry["path"]: entry for entry in review["update_plan"]["pages"]}
        page_plan_sha = inventory_digest(plans[page["path"]])
    else:
        page_plan_sha = review["rebuild_plan"]["pages"][str(page["source_page"])]["record_sha256"]

    global_plan_sha = inventory_digest(shared_page_requirements(review))

    def validate_target(view, target):
        attestation = target.get("review")
        fields = {"input_sha256", "assessment_sha256", "assessment", "captures"}
        if not isinstance(attestation, dict) or set(attestation) not in [fields, fields | {"partitions"}]:
            raise ValueError("Unabhängige visuelle Darstellungsfreigabe fehlt")
        record = database.session.get(WebsiteImageQuality, (build.customer_id, attestation["input_sha256"], presentation_policy))
        if record is None or record.content is not None or record.sha256 != inventory_digest(record.assessment):
            raise ValueError("Persistenter visueller Prüfnachweis fehlt oder wurde verändert")
        context, assessment = record.assessment["context"], record.assessment["review"]
        if assessment != {key: value for key, value in attestation.items() if key != "captures"}:
            raise ValueError("Visuelle Darstellungsfreigabe widerspricht ihrer unabhängig gespeicherten Prüfung")
        if not validate_presentation_decision(context, assessment):
            raise ValueError("Visuelle Darstellungsprüfung ist nicht vollständig bestanden")
        bounded = {key: value for key, value in target.items() if key != "review"}
        bounded["tiles"] = [{"top": tile["top"], "image": {key: tile["image"][key] for key in ["sha256", "bytes"]}} for tile in target["tiles"]]
        if (
            context["source_sha256"] != inventory_digest(review["source"])
            or context["source_page"] != page["source_page"]
            or context["width"] != view["width"]
            or context["target"] != bounded
            or context["publication"] != review["function_execution"]["identity"]
            or context["rebuild_record_sha256"] != page_plan_sha
            or context.get("website_rebuild_record_sha256") != global_plan_sha
            or context["assessment_program_sha256"] != presentation_program_sha256()
        ):
            raise ValueError("Visuelle Darstellungsprüfung gehört zu einer anderen Seite, Veröffentlichung oder Prüfversion")
        captures = attestation["captures"]
        if not isinstance(captures, list) or len(captures) != len(target["tiles"]):
            raise ValueError("Visuelle Darstellungsprüfung benötigt alle persistenten eigenen Bildabschnitte")
        for digest, tile in zip(captures, target["tiles"], strict=True):
            saved = database.session.scalar(
                select(WebsitePresentationView)
                .where(WebsitePresentationView.build_id == build_id, WebsitePresentationView.capture_sha256 == digest)
                .options(defer(WebsitePresentationView.screenshot))
            )
            identity = {
                "source_sha256": context["source_sha256"],
                "publication": context["publication"],
                "source_page": context["source_page"],
                "width": context["width"],
                "path": target["path"],
                "top": tile["top"],
                "image": tile["image"],
            }
            if saved is None or saved.proof != identity or saved.capture_sha256 != inventory_digest(identity):
                raise ValueError("Persistenter Darstellungsbildbeleg fehlt oder wurde seiner ursprünglichen Seite entzogen")
            if saved.screenshot_sha256 != tile["image"]["sha256"]:
                raise ValueError("Persistenter Darstellungsbildbeleg besitzt widersprüchliche Bildbytes")

    findings = []
    for view in views:
        for target in view.get("presentation", []):
            collect_check(
                "presentation_record",
                target.get("path", page["path"]),
                lambda view=view, target=target: validate_target(view, target),
                findings,
            )
    require_no_findings("media_quality", findings)
