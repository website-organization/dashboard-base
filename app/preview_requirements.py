import hashlib
import json

from app.agent_context import AgentRequestError, build_context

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


def matches_publication(build, publication):
    if not publication:
        return False
    source_tree = (build.review or {}).get("source_tree")
    if source_tree and publication.get("source_tree"):
        return source_tree == publication["source_tree"]
    return publication["commit"] == build.commit_sha


def build_review_error(build, publication):
    if not build or build.status != "PUSHED" or not build.commit_sha:
        return "Website-Erstellung ist noch nicht erfolgreich abgeschlossen."
    try:
        _, brief = build_context({"build_id": build.id})
    except AgentRequestError as error:
        return str(error)
    identity = hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
    review = build.review or {}
    if review.get("request") != identity:
        return "Die Erstellungsfreigabe wurde seit diesem Build geändert."
    if any(review.get("checks", {}).get(name) != "PASSED" for name in build_checks):
        return "Verbindliche Build-Prüfungen sind noch nicht vollständig bestanden."
    if not matches_publication(build, publication):
        return "Der geprüfte Website-Build ist noch nicht veröffentlicht."
    return None
