from app.acceptance_contract import acceptance_ready
from app.acceptance_report import digest
from app.build_review_metadata import build_review_metadata


def acceptance_gate_error(build, publication):
    review = build_review_metadata(build)
    if review.get("independent_website"):
        from app.website_project_gate import project_workflow_error

        if reason := project_workflow_error(review):
            return reason
        release = review.get("validated_release", {})
        if not publication or any(release.get(key) != publication.get(key) for key in ("commit", "sequence", "source_tree")):
            return "Die geprüfte Website ist noch nicht veröffentlicht."
        return None
    if build.update_request_id and "pipeline" not in review:
        return None
    if not acceptance_ready(review):
        return "Der vollständige automatische Prüfplan ist noch nicht bestanden."
    report = review["acceptance"]
    identity = report["plan"]["identity"]
    expected = {"original": digest(review.get("source", {})), "rebuild": digest(review.get("rebuild_plan"))}
    expected["update"] = digest(review.get("update_plan"))
    expected["contracts"] = digest(review.get("function_contracts"))
    expected["functions"] = digest(review.get("function_planning"))
    if review.get("pipeline", {}).get("technical_cleanup_policy"):
        release = review.get("technical_cleanup", {}).get("release")
        if not release or release.get("outer_round") != review["pipeline"]["round"]:
            return "Die technische Freigabe fehlt oder gehört zu einer anderen Schleife."
        expected["technical_cleanup"] = digest(release)
    if any(identity.get(key) != value for key, value in expected.items()):
        return "Der Prüfplan gehört nicht mehr zur aktuellen Originalerfassung und Planung."
    if not publication:
        return "Der gemeinsam geprüfte Website-Stand ist noch nicht veröffentlicht."
    if identity.get("source_tree") != publication.get("source_tree"):
        return "Der eingefrorene Prüfplan gehört zu einem anderen Quellbaum."
    if identity.get("artifact") != review.get("validated_release") or any(
        (identity.get("artifact") or {}).get(key) != publication.get(key) for key in ("commit", "sequence", "source_tree")
    ):
        return "Der Prüfplan gehört nicht zum aktuellen gebauten Website-Stand."
    if identity.get("artifact_files") != digest(review.get("validated_artifact", {}).get("files", {})):
        return "Die gebauten Dateien stimmen nicht mehr mit dem Prüfplan überein."
    for name in ("selective_build", "publication", "reachability", "preview_protection", "browser", "media_quality"):
        evidence = report["checks"][name].get("evidence", {})
        if any(evidence.get(key) != publication.get(key) for key in ("commit", "sequence", "source_tree")):
            return "Der gemeinsame Prüfbericht gehört nicht zur aktuellen Vorschau-Version."
    return None
