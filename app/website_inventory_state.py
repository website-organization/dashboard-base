from app.preview_approval_state import preview_ready
from app.preview_requirements import matches_publication


def publication_status(publication, customer, build, failed_job, error):
    if error:
        return "FAILED", error
    pipeline = (build.review or {}).get("pipeline", {}) if build else {}
    if build and build.status != "PUSHED" and not failed_job and pipeline.get("status") == "RUNNING":
        return "BUILD_PENDING", None
    if build and build.status in {"FAILED", "SOURCE_REVIEW", "VALIDATION_FAILED"}:
        cause = (
            "Originalfunktionen benötigen eine Prüfung."
            if build.status == "SOURCE_REVIEW"
            else "Website-Erstellung hat die Prüfungen nicht bestanden."
        )
        return "FAILED", cause
    if failed_job:
        return "FAILED", "Website-Erstellung oder Vorschauprüfung ist fehlgeschlagen."
    if build and build.status != "PUSHED":
        return "BUILD_PENDING", None
    if not publication:
        return ("PUBLICATION_PENDING", None) if build else ("NOT_PUBLISHED", None)
    if build and not matches_publication(build, publication):
        return "PUBLICATION_PENDING", "Der zuletzt erstellte Website-Stand ist noch nicht veröffentlicht."
    if customer:
        return ("READY", None) if preview_ready(customer, publication, build) else ("REVIEW_PENDING", None)
    return "PUBLISHED", None
