from sqlalchemy import or_, select

from app.database import database
from app.models import Customer, CustomerOrder, Domain, Invoice, Job, JobLog, UpdateRequest, WebsiteBuild


def case_jobs(customer_id):
    slug = database.session.scalar(select(Customer.slug).where(Customer.id == customer_id))
    builds = [str(value) for value in database.session.scalars(select(WebsiteBuild.id).where(WebsiteBuild.customer_id == customer_id))]
    updates = [str(value) for value in database.session.scalars(select(UpdateRequest.id).where(UpdateRequest.customer_id == customer_id))]
    orders = [str(value) for value in database.session.scalars(select(CustomerOrder.id).where(CustomerOrder.customer_id == customer_id))]
    invoices = [str(value) for value in database.session.scalars(select(Invoice.id).where(Invoice.customer_id == customer_id))]
    domains = [str(value) for value in database.session.scalars(select(Domain.id).where(Domain.customer_id == customer_id))]
    return select(Job).where(
        or_(
            Job.kind.in_(["BUILD", "PREVIEW"]) & Job.payload["build_id"].astext.in_(builds),
            (Job.kind == "UPDATE") & Job.payload["update_request_id"].astext.in_(updates),
            (Job.kind == "INVOICE") & Job.payload["order_id"].astext.in_(orders),
            (Job.kind == "PAYMENT_MATCH") & Job.payload["invoice_id"].astext.in_(invoices),
            (Job.kind == "PUBLISH") & Job.payload["domain_id"].astext.in_(domains),
            (Job.kind == "WEBSITE_HEALTH") & (Job.payload["slug"].astext == slug),
            (Job.kind == "DEMO_CLEANUP") & (Job.payload["customer_id"].astext == customer_id),
            (Job.kind == "MAIL")
            & (
                (Job.payload == {"template": "PREVIEW", "customer_id": customer_id})
                | ((Job.payload["template"].astext == "INVOICE") & Job.payload["invoice_id"].astext.in_(invoices))
            ),
        )
    )


def cancel_case_jobs(customer_id):
    for job in database.session.scalars(case_jobs(customer_id).with_for_update()):
        if job.status in {"PENDING", "RUNNING", "FAILED"}:
            job.status, job.last_error = "CANCELLED", "MOCK_RUN_RESET"
            job.lease_token, job.lease_until = None, None
            database.session.add(JobLog(job_id=job.id, event="CANCELLED:MOCK_RUN_RESET"))
