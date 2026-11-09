import secrets

from sqlalchemy import or_, select

from app.database import database
from app.demo_retirement import retirement_reason
from app.models import Customer, Job, JobLog, MockRun, MockRunSite, UpdateRequest, WebsiteBuild
from app.queue import enqueue
from app.website_publication import publication_slugs, published_website


def cancel_expired_demo_jobs(customer):
    builds = [str(value) for value in database.session.scalars(select(WebsiteBuild.id).where(WebsiteBuild.customer_id == customer.id))]
    updates = [str(value) for value in database.session.scalars(select(UpdateRequest.id).where(UpdateRequest.customer_id == customer.id))]
    affected = or_(
        (Job.kind.in_(["BUILD", "PREVIEW"])) & Job.payload["build_id"].astext.in_(builds),
        (Job.kind == "UPDATE") & Job.payload["update_request_id"].astext.in_(updates),
        (Job.kind == "MAIL") & (Job.payload == {"template": "PREVIEW", "customer_id": customer.id}),
    )
    for job in database.session.scalars(select(Job).where(affected, Job.status.in_(["PENDING", "RUNNING", "FAILED"])).with_for_update()):
        job.status, job.last_error = "CANCELLED", "DEMO_EXPIRED"
        job.lease_token, job.lease_until = None, None
        database.session.add(JobLog(job_id=job.id, event="CANCELLED:DEMO_EXPIRED"))


def schedule_demo_cleanup():
    slugs = publication_slugs()
    if not slugs:
        return
    query = select(Customer).where(Customer.slug.in_(slugs)).order_by(Customer.id).with_for_update(skip_locked=True)
    for customer in database.session.scalars(query):
        controlled = select(MockRunSite.id).join(MockRun).where(MockRunSite.customer_id == customer.id, MockRun.active_slot == 1)
        if database.session.scalar(controlled.limit(1)):
            continue
        publication = published_website(customer.slug)
        reason = retirement_reason(customer, publication)
        if not reason:
            continue
        if reason == "EXPIRED":
            cancel_expired_demo_jobs(customer)
        key = f"demo-cleanup:{customer.id}:{publication['sequence']}:{publication['commit']}"
        enqueue(
            "DEMO_CLEANUP",
            key,
            {"customer_id": customer.id, "publication": publication, "reason": reason, "operation": secrets.token_hex(16), "state": {}},
        )
    database.session.commit()
