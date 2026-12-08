from flask import abort, g
from sqlalchemy import select

from app.database import database
from app.job_context import job_query
from app.job_deletion_cascade import deletion_builds, deletion_jobs
from app.job_deletion_git import generation_deletion_git
from app.job_history import cancel_job
from app.job_report_legacy import build_job_ids
from app.models import AuditLog, Customer, Domain, Job, JobLog, Target, WebsiteBuild


def deletion_pending(job):
    return job.wait_reason == "DELETE_REQUESTED"


def can_delete_job(job, build):
    return (
        job.kind in {"BUILD", "PREVIEW", "UPDATE"}
        and job.status in {"DONE", "COMPLETED", "FAILED", "CANCELLED"}
        and build is not None
        and job.wait_reason not in {"DELETE_REQUESTED", "CLEANUP_REQUESTED"}
    )


def lock_deletion_customer(build, deleting=(), deleting_jobs=()):
    customer = database.session.get(Customer, build.customer_id)
    if customer is None:
        abort(409, "Zugehöriger Kunde fehlt")
    database.session.execute(select(Target).where(Target.id == customer.target_id).with_for_update())
    customer = database.session.scalar(select(Customer).where(Customer.id == customer.id).with_for_update())
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id))
    if customer.live or domain and (domain.active_publication or domain.publish_state in {"PENDING", "PUBLISHING", "LIVE"}):
        abort(409, "Diese Erstellung wird für eine Live-Website verwendet und kann hier nicht gelöscht werden")
    dependent = database.session.scalar(
        select(WebsiteBuild.id)
        .where(
            WebsiteBuild.id != build.id,
            WebsiteBuild.id.not_in(deleting),
            WebsiteBuild.customer_id == customer.id,
            WebsiteBuild.review_summary["form_backend_source_build"].astext == str(build.id),
        )
        .limit(1)
    )
    if dependent is not None:
        abort(409, "Ein anderer Website-Auftrag verwendet noch das Formularbackend dieser Erstellung")
    later = database.session.scalar(
        select(WebsiteBuild.id)
        .join(Customer, Customer.id == WebsiteBuild.customer_id)
        .where(Customer.target_id == customer.target_id, WebsiteBuild.id > build.id, WebsiteBuild.id.not_in(deleting))
        .limit(1)
    )
    if later is not None:
        abort(409, "Für diesen Lead existiert ein späterer Auftrag; bitte zuerst die späteren Aufträge löschen")
    active = database.session.execute(
        job_query().where(
            Target.id == customer.target_id,
            Job.kind.in_(["BUILD", "PREVIEW", "UPDATE"]),
            Job.status.in_(["PENDING", "RUNNING"]),
            Job.id.not_in(deleting_jobs),
        )
    ).first()
    if active is not None:
        abort(409, "Für diesen Lead ist noch ein Website-Auftrag aktiv; bitte zuerst beenden")
    return customer


def request_job_deletion(row, identifiers):
    build = row[4]
    if build is None:
        abort(409, "Zugehörige Website-Erstellung fehlt")
    builds = deletion_builds(build)
    deleting = [entry.id for entry in builds]
    jobs = deletion_jobs(builds, lock=True)
    own = set(database.session.scalars(build_job_ids(build)))
    if not own or any(job.id in own and job.status in {"PENDING", "RUNNING"} for job in jobs):
        abort(409, "Die Website-Erstellung muss vor dem Löschen beendet werden")
    if any(job.wait_reason == "CLEANUP_REQUESTED" for job in jobs):
        abort(409, "Die Daten werden bereits bereinigt; bitte anschließend löschen")
    for entry in builds:
        lock_deletion_customer(entry, deleting, [job.id for job in jobs])
        with generation_deletion_git(entry, deleting):
            pass
    for job in jobs:
        if job.kind not in {"BUILD", "PREVIEW", "UPDATE"}:
            abort(409, "Nur Website-Generierungsaufträge können hier gelöscht werden")
        if job.status in {"PENDING", "RUNNING"}:
            cancel_job(job, "DELETE_REQUESTED")
            job.paused = False
        job.wait_reason = "DELETE_REQUESTED"
        database.session.add(JobLog(job_id=job.id, event="DELETE_REQUESTED"))
    database.session.add(AuditLog(actor_id=g.user.id, action="DELETE_GENERATION_REQUESTED", entity=str(min(own))))
    database.session.commit()
