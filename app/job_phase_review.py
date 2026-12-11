from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest
from app.build_review_metadata import metadata_path
from app.job_capture_summary import capture_report_source, raw_metadata_value
from app.job_planning_review import planning_report_review
from app.phase_state_values import PhaseStateValues

runtime_fields = {"source_page_goals", "source_document_goals", "active_phase_data"}


def phase_report_review(build, phase=None, capture_summary=False, capture_index=None):
    if build is None:
        return {}
    summary = getattr(build, "review_summary", None) or {}
    if not summary.get("independent_website"):
        return build.review or {}
    from app.website_phase_git_recovery import pending_git_restore

    if pending := pending_git_restore(build.id):
        return pending
    try:
        with artifact_manifest(build.id, create=False, snapshot=True) as (directory, manifest):
            state = manifest.get("state", {})
        if state.get("policy") != 2:
            return build.review or {}
        fields = state["fields"]
        current = summary.get("job_view", {}).get("pipeline", {}).get("phase")
        fast_capture = (
            phase == current == 0 and not fields.get("original_capture_reconciliation") and not fields.get("original_failure_classification")
        )
        values = PhaseStateValues(directory, manifest, excluded_fields=runtime_fields)
        if phase in {5, 6} and summary.get("job_view", {}).get("pipeline", {}).get("policy") not in {7, 8}:
            return planning_report_review(values, fields)
        selected = {key: value for key, value in fields.items() if not (fast_capture and key == "source")}
        review = values.unpack(selected)
        if fast_capture:
            review["source"] = capture_report_source(values, fields.get("source"), capture_summary, capture_index)
        goals = raw_metadata_value(values, fields.get("source_page_goals")) or {}
        review["source_page_goals"] = {
            key: {name: metadata_path(values, entry, (name,)) for name in ("url", "status", "step", "error")} for key, entry in goals.items()
        }
        return review
    except (FileNotFoundError, ArtifactOwnerMismatch):
        return summary
