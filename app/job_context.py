from sqlalchemy import String, and_, case, cast, or_, select

from app.models import Customer, CustomerOrder, Domain, Invoice, Job, Target, UpdateRequest, WebsiteBuild

system_kinds = {
    "WEBSITE_HEALTH",
    "BANK_SYNC",
    "MAIL_SYNC",
    "MAIL_RECEIVE",
    "HOSTING_SYNC",
    "SYSTEM_MAIL",
    "WEBSITE_FORM_MAIL",
    "ADMIN_TEST",
    "MOCK_RUN",
    "E2E_SEQUENCE",
}


def payload_owner(model, key):
    return select(model.customer_id).where(cast(model.id, String) == Job.payload[key].astext).correlate(Job).scalar_subquery()


def job_query():
    owner = case(
        (Job.kind.in_(["BUILD", "PREVIEW"]), payload_owner(WebsiteBuild, "build_id")),
        (Job.kind == "UPDATE", payload_owner(UpdateRequest, "update_request_id")),
        (Job.kind == "INVOICE", payload_owner(CustomerOrder, "order_id")),
        (Job.kind == "PUBLISH", payload_owner(Domain, "domain_id")),
        (Job.kind.in_(["MAIL", "PAYMENT_MATCH"]) & Job.payload["invoice_id"].is_not(None), payload_owner(Invoice, "invoice_id")),
        else_=Job.payload["customer_id"].astext,
    )
    return (
        select(Job, Customer, Target, Domain, WebsiteBuild)
        .select_from(Job)
        .outerjoin(
            Customer,
            or_(
                and_(Job.kind != "WEBSITE_HEALTH", Customer.id == owner),
                and_(Job.kind == "WEBSITE_HEALTH", Customer.slug == Job.payload["slug"].astext),
            ),
        )
        .outerjoin(Target, Target.id == Customer.target_id)
        .outerjoin(Domain, Domain.customer_id == Customer.id)
        .outerjoin(
            WebsiteBuild,
            or_(
                and_(Job.kind.in_(["BUILD", "PREVIEW"]), cast(WebsiteBuild.id, String) == Job.payload["build_id"].astext),
                and_(Job.kind == "UPDATE", cast(WebsiteBuild.update_request_id, String) == Job.payload["update_request_id"].astext),
            ),
        )
    )


def related_jobs(job, customer, build):
    matches = [Job.id == job.id]
    if build:
        matches.append(Job.kind.in_(["BUILD", "PREVIEW"]) & (Job.payload["build_id"].astext == str(build.id)))
        if build.update_request_id:
            matches.append((Job.kind == "UPDATE") & (Job.payload["update_request_id"].astext == str(build.update_request_id)))
    if customer and job.kind in {"INVOICE", "PAYMENT_MATCH", "MAIL"}:
        invoice = payload_owner(Invoice, "invoice_id")
        order = payload_owner(CustomerOrder, "order_id")
        matches.extend(
            [
                (Job.kind == "INVOICE") & (order == customer.id),
                (Job.kind == "PAYMENT_MATCH") & (invoice == customer.id),
                (Job.kind == "MAIL") & (Job.payload["template"].astext == "INVOICE") & (invoice == customer.id),
            ]
            if job.kind != "MAIL" or job.payload.get("template") == "INVOICE"
            else []
        )
    return job_query().where(or_(*matches)).order_by(Job.id)
