from datetime import UTC, datetime

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.job_deferred import JobDeferred
from app.mock_run_state import owned_run_site, save_mock_step
from app.models import Domain, Job
from app.preview_deletion import request_preview_deletion
from app.website_build import runner_options
from app.website_health import perform_health
from app.website_publication import publication_root, published_website
from app.website_repository import website_repository


def retirement_case_state(case_id, preserved):
    case, run, _, customer = owned_run_site(case_id)
    if not customer or not case.report.get("updated_live_task_id"):
        raise ValueError("Erfolgreich geprüfte eigene Mock-Livewebsite erforderlich")
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id))
    publication = case.report["updated"]["publication"]
    if preserved:
        if not customer.live or not domain or domain.active_publication != publication:
            raise ValueError("Eigene unveränderte Live-Veröffentlichung fehlt")
    elif customer.live or domain and domain.active_publication:
        raise ValueError("Produktivroute muss vor der Quellbereinigung abgeschaltet sein")
    return case, run, customer, publication


def save_retirement_check(case_id, proof):
    check_job_lease()
    case, _, _, _ = owned_run_site(case_id, locked=True)
    case.report = {**case.report, "preview_retirement": proof}
    check_job_lease(lock=True)
    database.session.commit()


def begin_preview_retirement(case_id, preserved):
    case, run, customer, publication = retirement_case_state(case_id, preserved)
    existing = case.report.get("preview_retirement")
    if existing:
        if existing["source_preserved"] is not preserved or existing["publication"] != publication:
            raise ValueError("Vorschau-Löschprüfung wurde geändert")
        return existing
    key = f"demo-manual-cleanup:{customer.id}:{publication['sequence']}:{publication['commit']}"
    job = database.session.scalar(select(Job).where(Job.deduplication_key == key))
    if job is None:
        job = request_preview_deletion(
            case.slug,
            {"commit": publication["commit"], "sequence": publication["sequence"], "confirmed": True},
            run.requested_by,
        )
    if (
        job.kind != "DEMO_CLEANUP"
        or job.payload["customer_id"] != customer.id
        or job.payload["reason"] != "ADMIN"
        or job.payload["publication"] != publication
        or job.payload["state"].get("requested_by") != run.requested_by
    ):
        raise ValueError("Eigener Admin-Löschauftrag fehlt")
    proof = {"job_id": job.id, "source_preserved": preserved, "publication": publication, "status": "RUNNING"}
    save_retirement_check(case_id, proof)
    return proof


def verify_preview_retirement(case_id, preserved):
    proof = begin_preview_retirement(case_id, preserved)
    if proof["status"] == "PASSED":
        return proof
    job = database.session.get(Job, proof["job_id"])
    if not job or job.status in {"FAILED", "CANCELLED"}:
        raise ValueError("Eigener Vorschau-Löschauftrag ist fehlgeschlagen")
    if job.status != "DONE":
        database.session.rollback()
        raise JobDeferred("MOCK_SCENARIO_PENDING", 5)
    state = job.payload["state"]
    if state.get("stage") != "RETIRED" or state.get("source_preserved") is not preserved:
        raise ValueError("Vorschau wurde nicht mit der erwarteten Quellbehandlung entfernt")
    case, _, _, publication = retirement_case_state(case_id, preserved)
    slug = case.slug
    if published_website(slug) or (publication_root() / slug).exists() or (publication_root() / slug).is_symlink():
        raise ValueError("Eigene Vorschau ist nach der Löschung noch vorhanden")
    database.session.rollback()
    with website_repository(slug, **runner_options()) as repository:
        directory = "all_websites/" + slug
        exists = bool(repository.git("ls-tree", "HEAD", "--", directory))
        if exists != preserved or preserved and repository.git("rev-parse", "HEAD:" + directory) != publication["source_tree"]:
            raise ValueError("Quellordner entspricht nicht dem erwarteten Löschzustand")
    if preserved and perform_health(slug, "production").status != "PASSED":
        raise ValueError("Livewebsite ist nach der Vorschau-Löschung nicht unverändert erreichbar")
    proof = {**proof, "status": "PASSED", "source_commit": state.get("source_commit"), "checked_at": datetime.now(UTC).isoformat()}
    if not preserved and not proof["source_commit"]:
        raise ValueError("Tatsächlicher Lösch-Commit fehlt")
    save_retirement_check(case_id, proof)
    return proof


def retire_case_preview(case):
    verify_preview_retirement(case.id, True)
    save_mock_step(case, "COMPLETE", complete=True)
