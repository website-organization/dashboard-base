import hashlib
import json

from app.acceptance_gate import acceptance_gate_error
from app.agent_context import AgentRequestError, build_context
from app.build_review_metadata import build_review_metadata
from app.source_function_review import source_function_review_error
from app.update_context import UpdateAuthorizationError

build_checks = {
    "lint",
    "selective_build",
    "formatting",
    "original_text",
    "original_links",
    "original_forms",
    "viewport",
    "media",
    "static_media_references",
}
manual_checks = (
    "desktop_navigation",
    "desktop_layout",
    "desktop_media",
    "desktop_functions",
    "mobile_navigation",
    "mobile_layout",
    "mobile_media",
    "mobile_functions",
)


def required_build_checks(build):
    if build_review_metadata(build).get("independent_website"):
        completed = build_review_metadata(build).get("pipeline", {}).get("status") in {"PASSED", "COMPLETED"}
        return {"selective_build"} if completed else {"iteration_inspection", "selective_build"}
    required = build_checks
    if build_review_metadata(build).get("pipeline", {}).get("technical_cleanup_policy"):
        required = required - {"lint", "formatting"} | {"technical_cleanup"}
    if build.update_request_id:
        return required - {"original_text", "original_links", "original_forms"} | {"update_scope", "local_links", "existing_forms"}
    return required


def required_artifact_checks(build):
    if "pipeline" in build_review_metadata(build):
        return {"selective_build"}
    return required_build_checks(build)


def matches_publication(build, publication):
    if not publication:
        return False
    source_tree = build_review_metadata(build).get("source_tree")
    if source_tree and publication.get("source_tree"):
        return source_tree == publication["source_tree"]
    return publication["commit"] == build.commit_sha


def build_review_error(build, publication):
    if not build or build.status != "PUSHED" or not build.commit_sha:
        return "Website-Erstellung ist noch nicht erfolgreich abgeschlossen."
    try:
        _, brief = build_context({"build_id": build.id})
    except (AgentRequestError, UpdateAuthorizationError) as error:
        return str(error)
    identity = hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
    review = build_review_metadata(build)
    if review.get("request") != identity:
        return "Die Erstellungsfreigabe wurde seit diesem Build geändert."
    if any(review.get("checks", {}).get(name) != "PASSED" for name in required_build_checks(build)):
        return "Verbindliche Build-Prüfungen sind noch nicht vollständig bestanden."
    if not matches_publication(build, publication):
        return "Der geprüfte Website-Build ist noch nicht veröffentlicht."
    return acceptance_gate_error(build, publication) or source_function_review_error(build, publication)
