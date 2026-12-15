from contextlib import suppress

from flask import abort, request
from sqlalchemy import and_, func, or_, select

from app.build_review_metadata import reuse_review_metadata
from app.customer_documents import customer_documents
from app.customer_stages import customer_categories, customer_stage
from app.database import database
from app.demo_preparation import active_demo_jobs
from app.demo_work import demo_jobs
from app.models import Customer, CustomerOrder, Domain, Invoice, MailDelivery, Target, WebsiteBuild, WebsiteHealth
from app.pagination import requested_page
from app.payment_matching import invoice_problem
from app.portal_address import admin_review_url, customer_portal_url
from app.preview_address import preview_url
from app.preview_approval_state import review_context
from app.website_health import health_record
from app.website_publication import PublicationUnavailable, published_website


def customer_query():
    candidates = database.session.scalars(
        select(Invoice).where(Invoice.status == "PAID", Invoice.payment_checked_at.is_not(None), Invoice.received_amount >= Invoice.amount)
    )
    verified = [invoice.id for invoice in candidates if invoice_problem(invoice) is None]
    latest_id = select(func.max(WebsiteBuild.id)).where(WebsiteBuild.customer_id == Customer.id, WebsiteBuild.status != "UNCHANGED")
    latest_id = latest_id.correlate(Customer).scalar_subquery()
    paid = and_(
        Invoice.id.in_(verified),
        Invoice.status == "PAID",
        Invoice.payment_checked_at.is_not(None),
        Invoice.received_amount >= Invoice.amount,
        Invoice.amount > 0,
        CustomerOrder.confirmed_at.is_not(None),
        CustomerOrder.invoice_amount == Invoice.amount,
        func.encode(func.sha256(Invoice.document), "hex") == Invoice.document_sha256,
        Invoice.snapshot["reference"].astext == Invoice.reference,
    )
    category = customer_stage(paid)
    query = (
        select(Customer, Target, CustomerOrder, Invoice, Domain, category)
        .select_from(Customer)
        .join(Target, Target.id == Customer.target_id)
        .where(Target.email_approved.is_(True), Target.consent_at.is_not(None), Target.telephone_status == "EMAIL_APPROVED")
        .outerjoin(CustomerOrder, CustomerOrder.customer_id == Customer.id)
        .outerjoin(Invoice, Invoice.customer_id == Customer.id)
        .outerjoin(Domain, Domain.customer_id == Customer.id)
        .outerjoin(WebsiteBuild, WebsiteBuild.id == latest_id)
    )
    return query, category


def customer_record(row, prepared_review=None):
    customer, target, order, invoice, domain, category = row
    approval, publication, checked = None, None, None
    if category in {"DEMO_PREPARING", "DEMO_UPDATING", "DEMO_REVIEW"}:
        with suppress(PublicationUnavailable):
            approval, _, _, publication, checked = prepared_review if prepared_review is not None else review_context(customer.slug)
    else:
        with suppress(PublicationUnavailable):
            publication = published_website(customer.slug)
    if checked is None:
        health = database.session.scalar(select(WebsiteHealth).where(WebsiteHealth.slug == customer.slug, WebsiteHealth.mode == "preview"))
        checked = health_record(health, publication, preview_url(customer.slug))
    return {
        "work": [job.id for job in active_demo_jobs(customer)] if category in {"DEMO_PREPARING", "DEMO_UPDATING"} else [],
        "preview_health": checked,
        "preview_delivery_id": database.session.scalar(
            select(MailDelivery.id)
            .where(MailDelivery.customer_id == customer.id, MailDelivery.template == "PREVIEW", MailDelivery.status == "SENT")
            .order_by(MailDelivery.sent_at.desc(), MailDelivery.id.desc())
            .limit(1)
        ),
        "target_id": target.id,
        "customer_id": customer.access_code,
        "slug": customer.slug,
        "contact_person": target.contact_person,
        "email": target.email,
        "phone_number": target.phone_number,
        "source_url": target.url,
        "billing": order.billing if order else None,
        "category": category,
        "invoice_status": invoice.status if invoice else None,
        "domain": domain.hostname if domain else None,
        "domain_status": domain.publish_state if domain else None,
        "live_published_at": domain.live_published_at.isoformat() if domain and domain.live_published_at else None,
        "hosting_server_id": customer.hosting_server_id,
        "customer_url": admin_review_url(customer.access_code)
        if category in {"DEMO_NOT_STARTED", "DEMO_PREPARING", "DEMO_UPDATING", "DEMO_REVIEW"}
        else customer_portal_url("/portal/login"),
        "preview_url": preview_url(customer.slug),
        "approval": approval,
        "documents": customer_documents(customer),
    }


@reuse_review_metadata
def list_customer_inventory():
    page, size = requested_page()
    category = request.args.get("category")
    search = request.args.get("search", "").strip()
    if category and category not in customer_categories or len(search) > 200:
        abort(400, "Ungültiger Kundenfilter")
    query, workflow = customer_query()
    if search:
        columns = [Customer.access_code, Customer.slug, Target.contact_person, Target.email, Target.phone_number, Domain.hostname]
        query = query.where(or_(*(column.icontains(search, autoescape=True) for column in columns)))
    ready, reviews = [], {}
    candidates = database.session.execute(query.where(workflow == "DEMO_REVIEW").add_columns(WebsiteBuild)).all()
    slugs = [row[0].slug for row in candidates]
    health = database.session.scalars(select(WebsiteHealth).where(WebsiteHealth.mode == "preview", WebsiteHealth.slug.in_(slugs)))
    health = {record.slug: record for record in health}
    for row in candidates:
        try:
            loaded = {"customer": row[0], "build": row[-1], "health": health.get(row[0].slug), "jobs": []}
            prepared = review_context(row[0].slug, loaded=loaded)
            approval = prepared[0]
        except PublicationUnavailable:
            continue
        if approval["can_approve"] or approval["status"] == "APPROVED":
            ready.append(row[0].id)
            reviews[row[0].slug] = prepared
    query = query.where(
        workflow.not_in(["DEMO_PREPARING", "DEMO_REVIEW"])
        | and_(workflow == "DEMO_PREPARING", demo_jobs(Customer.id, False).correlate(Customer).exists())
        | and_(workflow == "DEMO_REVIEW", Customer.id.in_(ready))
    )
    all_rows = query.subquery()
    counts = dict.fromkeys(customer_categories, 0)
    counts.update(dict(database.session.execute(select(all_rows.c.category, func.count()).group_by(all_rows.c.category)).all()))
    if category:
        query = query.where(workflow == category)
    total = database.session.scalar(select(func.count()).select_from(query.subquery()))
    rows = database.session.execute(query.order_by(Customer.id.desc()).offset((page - 1) * size).limit(size))
    return {"items": [customer_record(row, reviews.get(row[0].slug)) for row in rows], "total": total, "counts": counts}
