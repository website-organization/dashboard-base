from datetime import UTC, datetime
from urllib.parse import urlsplit

from flask import abort
from sqlalchemy import or_, select

from app.build_creation import request_build
from app.database import database
from app.job_retry import prepare_build_retry
from app.models import AuditLog, Customer, Job, JobLog, Target, UpdateRequest, WebsiteBuild
from app.portal_updates import submit_portal_update
from app.preview_approval_state import latest_build
from app.preview_requirements import build_review_error
from app.website_publication import PublicationUnavailable, published_website


def active_demo_jobs(customer):
    builds = select(WebsiteBuild.id).where(WebsiteBuild.customer_id == customer.id)
    updates = select(UpdateRequest.id).where(UpdateRequest.customer_id == customer.id)
    return list(
        database.session.scalars(
            select(Job)
            .where(
                Job.kind.in_(["BUILD", "PREVIEW", "UPDATE"]),
                Job.status.in_(["PENDING", "RUNNING"]),
                or_(Job.payload["build_id"].as_integer().in_(builds), Job.payload["update_request_id"].as_integer().in_(updates)),
            )
            .order_by(Job.id)
        )
    )


def preparation_details(customer):
    build = latest_build(customer)
    jobs = active_demo_jobs(customer)
    target = database.session.get(Target, customer.target_id)
    source = target.url.strip()
    try:
        address = urlsplit(source)
        source = source if address.scheme in {"http", "https"} and address.hostname and not address.username else None
    except ValueError:
        source = None
    try:
        publication = published_website(customer.slug)
    except PublicationUnavailable:
        publication = None
    return {
        "build_id": build.id if build else 0,
        "build_status": build.status if build else "NOT_STARTED",
        "active": bool(jobs),
        "source_url": source,
        "can_build": not jobs and (not build or build.status != "PUSHED"),
        "can_change": bool(build and publication and not jobs and not build_review_error(build, publication)),
        "status_text": "Ein Website-Auftrag wird bearbeitet."
        if jobs
        else "Die Demo ist erstellt."
        if build and build.status == "PUSHED"
        else "Die Erstellung benötigt eine Prüfung."
        if build
        else "Die Demo wurde noch nicht erstellt.",
        "publication_available": bool(publication),
        "jobs": [{"id": job.id, "kind": job.kind, "status": job.status} for job in jobs],
    }


def lock_review_customer(customer, expected):
    database.session.execute(select(Target).where(Target.id == customer.target_id).with_for_update())
    customer = database.session.scalar(select(Customer).where(Customer.id == customer.id).with_for_update().execution_options(populate_existing=True))
    build = latest_build(customer)
    if type(expected) is not int or not 0 <= expected <= 2147483647 or expected != (build.id if build else 0):
        abort(409, "Der Website-Auftrag wurde geändert. Bitte den aktuellen Stand neu laden.")
    return customer, build


def start_review_build(customer, actor_id, expected):
    customer, build = lock_review_customer(customer, expected)
    if active_demo_jobs(customer):
        database.session.rollback()
        return
    if build and build.status == "PUSHED":
        abort(409, "Eine erstellte Demo bitte über einen Änderungsauftrag anpassen.")
    if build and build.update_request_id:
        key = "portal-update:" + str(build.update_request_id)
    else:
        request_build(database.session.get(Target, customer.target_id))
        key = "initial-build:" + customer.id
    job = database.session.scalar(select(Job).where(Job.deduplication_key == key).with_for_update())
    if job is None:
        abort(409, "Der Website-Auftrag ist nicht mehr verfügbar. Bitte im Aufträge-Tab prüfen.")
    if job.status == "FAILED":
        prepare_build_retry(job)
        job.status, job.attempts, job.last_error = "PENDING", 0, None
        job.available_at, job.lease_until, job.lease_token = datetime.now(UTC), None, None
        database.session.add(JobLog(job_id=job.id, event="ADMIN_DEMO_RETRY_REQUESTED"))
    elif job.status not in {"PENDING", "RUNNING"}:
        abort(409, "Dieser Auftrag benötigt eine Prüfung im Aufträge-Tab.")
    database.session.add(AuditLog(actor_id=actor_id, action="REQUEST_DEMO_BUILD", entity=customer.id))
    database.session.commit()


def change_review_demo(customer, actor_id, expected, prompt, key):
    customer, build = lock_review_customer(customer, expected)
    if not build or not preparation_details(customer)["can_change"]:
        abort(409, "Bitte zuerst die laufende Demo-Erstellung abschließen lassen.")
    customer.preview_status = "PENDING"
    record = submit_portal_update(customer, prompt, key, [])
    database.session.add(AuditLog(actor_id=actor_id, action="REQUEST_ADMIN_DEMO_CHANGE", entity=str(record.id)))
    database.session.commit()
