from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.domain_requests import request_domain_publish
from app.hosting_retirement import retire_hosting_reservations
from app.hosting_warning import evaluate_hosting_warning
from app.models import Customer, Domain, HostingServer, Invoice, Job, Target
from app.queue import enqueue


def schedule_hosting_sync():
    job = database.session.scalar(select(Job).where(Job.deduplication_key == "hosting-sync:v1"))
    if job is None:
        enqueue("HOSTING_SYNC", "hosting-sync:v1", {})
    elif job.status in {"DONE", "FAILED"} and job.available_at <= datetime.now(UTC):
        job.status, job.attempts, job.last_error = "PENDING", 0, None
    database.session.commit()


def retry_hosting_publications():
    identifiers = list(
        database.session.scalars(select(Domain.id).join(Invoice, Invoice.customer_id == Domain.customer_id).where(Invoice.status == "PAID"))
    )
    database.session.rollback()
    for identifier in identifiers:
        check_job_lease()
        query = select(Customer.target_id).join(Domain, Domain.customer_id == Customer.id).where(Domain.id == identifier)
        target = database.session.scalar(query)
        database.session.execute(select(Target).where(Target.id == target).with_for_update())
        customer = database.session.scalar(
            select(Customer).join(Domain, Domain.customer_id == Customer.id).where(Domain.id == identifier).with_for_update(of=Customer)
        )
        domain = database.session.scalar(select(Domain).where(Domain.id == identifier).with_for_update())
        if not customer or not domain:
            database.session.rollback()
            continue
        server = database.session.get(HostingServer, customer.hosting_server_id) if customer.hosting_server_id else None
        intent = (domain.publish_request or {}).get("intent", {})
        waiting = domain.publish_state in {"WAITING_CAPACITY", "WAITING_PREVIEW"}
        changed = server and server.version != intent.get("hosting_server_version")
        if waiting or changed:
            request_domain_publish(customer, domain)
        check_job_lease(lock=True)
        database.session.commit()


def sync_hosting(payload):
    from app.hosting_refresh import refresh_hosting_measurements

    if payload != {}:
        raise ValueError("Hosting-Messlauf benötigt einen eindeutigen leeren Auftragskontext")
    check_job_lease()
    refresh_hosting_measurements()
    retire_hosting_reservations()
    retry_hosting_publications()
    evaluate_hosting_warning()
    job = database.session.scalar(select(Job).where(Job.deduplication_key == "hosting-sync:v1").with_for_update())
    if job:
        job.available_at = datetime.now(UTC) + timedelta(seconds=30)
    check_job_lease(lock=True)
    database.session.commit()
