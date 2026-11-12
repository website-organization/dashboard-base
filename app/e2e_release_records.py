from datetime import UTC, datetime

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.e2e_versions import backend_versions, recorded_versions, valid_release
from app.models import MockBrowserTask, MockRunSite


def record_admin_execution(job):
    if job.kind != "ADMIN_TEST":
        raise ValueError("Backend-Testversion gehört zu einem anderen Auftrag")
    check_job_lease(lock=True)
    versions = backend_versions(job.payload.get("backend_versions", []))
    started = job.payload.get("execution_started_at") or (job.started_at or datetime.now(UTC)).isoformat()
    if versions == job.payload.get("backend_versions") and started == job.payload.get("execution_started_at"):
        return
    job.payload = {**job.payload, "backend_versions": versions, "execution_started_at": started}
    database.session.commit()


def record_mock_execution(run):
    versions = backend_versions(run.report.get("backend_versions", []))
    if versions == run.report.get("backend_versions") and run.report.get("started_at"):
        return
    check_job_lease(lock=True)
    run.report = {**run.report, "backend_versions": versions, "started_at": run.report.get("started_at") or datetime.now(UTC).isoformat()}
    database.session.commit()


def mock_recorded_versions(run):
    cases = list(database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id)))
    tasks = database.session.scalars(
        select(MockBrowserTask)
        .where(MockBrowserTask.case_id.in_([case.id for case in cases]))
        .order_by(MockBrowserTask.created_at, MockBrowserTask.id)
    )
    result = recorded_versions(
        run.report.get("backend_versions"), [task.proof.get("software_versions", []) if isinstance(task.proof, dict) else [] for task in tasks]
    )
    for case in cases:
        for phase in ["initial", "updated"]:
            candidate = case.report.get(phase)
            publication = candidate.get("publication") if isinstance(candidate, dict) else None
            if not isinstance(publication, dict):
                continue
            commit, sequence = publication.get("commit"), publication.get("sequence")
            if valid_release(commit) and commit != "local" and type(sequence) is int and sequence > 0:
                name = "Erste Version" if phase == "initial" else "Aktualisierte Version"
                result.append({"component": f"Website {case.slug} · {name}", "release": f"{commit} · Paket {sequence}"})
    return result
