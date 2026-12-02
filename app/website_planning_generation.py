from app.website_planning_handoff import website_planning_handoff
from app.website_planning_routes import designed_generation_paths
from app.website_snapshot import saved_response
from app.website_validation import SiteValidationError


def prepare_planned_generation(progress, workspace):
    handoff = website_planning_handoff(progress.state)
    if not handoff:
        return
    paths = designed_generation_paths(progress.state, 0, len(progress.state["source"]["pages"]))
    digest = handoff["website_planning_sha256"]
    changed = progress.state.get("website_generation_contract_sha256") != digest
    previous = set(progress.state.get("website_generation_paths", [])) | set(progress.state.get("website_obsolete_paths", []))
    obsolete = previous - set(paths)
    existing = set(workspace.inventory())
    if not changed and not obsolete.intersection(existing):
        return
    if obsolete & existing:
        workspace.apply({"files": [], "delete": sorted(obsolete & existing)})
    cursor = {"generation_next_page": 0, "generation_feedback": None} if changed else {}
    progress.save(
        "PLANNED_GENERATION_READY",
        website_generation_contract_sha256=digest,
        website_generation_paths=paths,
        website_obsolete_paths=sorted(obsolete),
        response=saved_response(workspace, progress.state.get("base_names", [])),
        **cursor,
    )


def validate_planned_page_changes(review, response, brief):
    if review.get("pipeline", {}).get("policy", 1) < 2:
        return response
    planned = set(designed_generation_paths(review, 0, len(review["source"]["pages"])))
    allowed = set(planned)
    for field in ("panorama_bindings", "catalog_bindings", "map_bindings", "interaction_bindings"):
        for binding in review.get(field, []):
            allowed.update(binding.get("files", []))
            if binding.get("path"):
                allowed.add(binding["path"])
    allowed.update(entry["path"] for entry in review.get("source_downloads", []) if entry.get("kind") == "HTML_PAGE")
    allowed.update(entry["file"] for plan in brief.get("static_alias_entries", []) for entry in plan.get("entries", []))
    unexpected = [entry["path"] for entry in response["files"] if entry["path"].endswith(".html") and entry["path"] not in allowed]
    removed = sorted(planned.intersection(response["delete"]))
    issues = [
        {"path": path, "code": "unplanned-public-page", "message": "Diese zusätzliche Seite ist im verbindlichen Design nicht vorgesehen."}
        for path in unexpected
    ]
    issues.extend(
        {"path": path, "code": "planned-page-removed", "message": "Eine verbindlich geplante Zielseite darf nicht entfernt werden."}
        for path in removed
    )
    if issues:
        raise SiteValidationError({"step": "implementation", "issues": issues})
    return response
