from flask import abort, jsonify, request

from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest
from app.build_review_metadata import build_review_metadata
from app.job_acceptance_report import job_acceptance_report
from app.job_phase_review import phase_report_review
from app.job_report_errors import JobRoundNotFound
from app.job_report_history import history_report
from app.job_report_storage import without_plan_contents
from app.phase_state_values import PhaseStateValues


def report_overview_review(build):
    review = build_review_metadata(build)
    if not review.get("independent_website"):
        return review
    try:
        with artifact_manifest(build.id, create=False, snapshot=True) as (directory, manifest):
            fields = manifest.get("state", {}).get("fields", {})
            values = PhaseStateValues(directory, manifest)
            review.update({key: values.unpack(fields[key]) for key in ("lead_git", "phase_retry_cleanup") if key in fields})
    except (FileNotFoundError, ArtifactOwnerMismatch):
        pass
    return review


def job_report_response(build, deleted):
    number, phase = request.args.get("round"), request.args.get("phase")
    compact = request.args.get("compact", "false")
    capture_summary, capture_index = request.args.get("capture_summary", "false"), request.args.get("capture_page")
    if (
        capture_summary not in {"true", "false"}
        or capture_index is not None
        and (not capture_index.isascii() or not capture_index.isdigit() or not 0 <= int(capture_index) <= 511)
    ):
        abort(400, "Ungültige Unterseitenansicht")
    if (capture_summary == "true" or capture_index is not None) and (phase != "0" or compact == "true"):
        abort(400, "Unterseitenansichten benötigen die Erfassungsphase")
    capture_index = int(capture_index) if capture_index is not None else None
    if number is not None and (not number.isascii() or not number.isdigit() or not 1 <= int(number) <= 2147483647):
        abort(400, "Ungültige Schleife")
    if compact not in {"true", "false"} or phase is not None and phase not in {str(value) for value in range(10)}:
        abort(400, "Ungültige Phasenansicht")
    if compact == "true" and phase is not None:
        abort(400, "Einzelne Phasendetails benötigen die vollständige Phasenansicht")
    try:
        selected = int(number) if number is not None else None
        index = int(phase) if phase is not None else None
        review = (
            report_overview_review(build)
            if build and compact == "true"
            else (phase_report_review(build, index, capture_summary == "true", capture_index) if phase is not None else None)
        )
        report = job_acceptance_report(
            build,
            review,
            selected,
            current_only=True,
            compact=compact == "true",
            phase_index=index,
            capture_summary=capture_summary == "true",
            capture_index=capture_index,
        )
        report = report or history_report(build, selected, current_only=True)
        if index is not None and report:
            for entry in report.get("rounds", []):
                entry["phases"] = {key: value for key, value in entry.get("phases", {}).items() if key == str(index)}
                pages = entry.get("work_pages", {}).get("0", [])
                if capture_index is not None:
                    pages = [page for page in pages if page["key"] == str(capture_index)]
                    entry.setdefault("work_pages", {})["0"] = pages
                if capture_summary == "true":
                    for page in pages:
                        page.update(details=[], files=[], findings=[])
            if capture_index is not None and not any(entry.get("work_pages", {}).get("0") for entry in report.get("rounds", [])):
                abort(404, "Unterseite fehlt")
        return jsonify(without_plan_contents(report) if deleted else report)
    except JobRoundNotFound:
        abort(404, "Prüfschleife fehlt")
