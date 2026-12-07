from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest
from app.build_review_metadata import build_review_metadata, metadata_path
from app.database import database
from app.job_descriptions import kind_labels
from app.job_workflow_query import workflow_query, workflow_root
from app.models import Customer, Job
from app.phase_state_values import PhaseStateValues
from app.portal_address import administration_url
from app.website_correction_schema import inspection_areas


def review_findings(build):
    if build is None:
        return []
    review = build_review_metadata(build)
    number = str(review.get("pipeline", {}).get("round", 1))
    findings, seen = [], set()

    def append(entries, area):
        for finding in entries or []:
            if finding.get("status", "OPEN") != "OPEN":
                continue
            problem = finding.get("problem") or finding.get("message") or finding.get("reason") or finding.get("subject")
            identity = finding.get("id") or problem
            if not problem or identity in seen:
                continue
            seen.add(identity)
            findings.append({"area": area, "problem": problem, "evidence": finding.get("evidence"), "expected": finding.get("expected")})

    try:
        with artifact_manifest(build.id, create=False) as (directory, manifest):
            values = PhaseStateValues(directory, manifest)
            fields = manifest.get("state", {}).get("fields", {})
            if review.get("pipeline", {}).get("policy") in {7, 8}:
                append(metadata_path(values, fields, ("admin_change", "inspection", "findings")), "Prüfung der Adminänderungen")
            for area, label in inspection_areas.items():
                append(metadata_path(values, fields, ("phase_results", number, "4", "areas", area, "findings")), label)
    except (FileNotFoundError, ArtifactOwnerMismatch):
        if review.get("pipeline", {}).get("policy") in {7, 8}:
            append(review.get("admin_change", {}).get("inspection", {}).get("findings", []), "Prüfung der Adminänderungen")
        for area, result in review.get("phase_results", {}).get(number, {}).get("4", {}).get("areas", {}).items():
            append(result.get("findings", []), inspection_areas.get(area, area))
    return findings


def review_jobs(customer):
    query = workflow_query().where(Customer.id == customer.id, Job.kind.in_(["BUILD", "PREVIEW", "UPDATE"]))
    return [
        {
            "id": row[5].id,
            "label": kind_labels.get(row[5].kind, row[5].kind),
            "status_text": "Läuft" if row[0].status in {"PENDING", "RUNNING"} else "Beendet",
            "url": administration_url() + f"/?job={row[5].id}#jobs",
            "findings": review_findings(row[4]),
        }
        for row in database.session.execute(query.order_by(workflow_root.id.desc()))
    ]
