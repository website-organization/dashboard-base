from contextlib import suppress

from flask import abort, request
from sqlalchemy import and_, case, func, or_, select

from app.customer_documents import customer_documents
from app.database import database
from app.models import Customer, CustomerOrder, Domain, Invoice, Target, WebsiteBuild
from app.pagination import requested_page
from app.preview_approval_state import review_context
from app.website_publication import PublicationUnavailable

customer_categories = ("EMAIL_APPROVED", "INVOICE_REQUESTED", "PAID_WAITING_APPROVAL", "PAID_IN_PROGRESS", "PAID_LIVE", "NO_CONSENT")


def customer_query():
    latest_id = select(func.max(WebsiteBuild.id)).where(WebsiteBuild.customer_id == Customer.id, WebsiteBuild.status != "UNCHANGED")
    latest_id = latest_id.correlate(Customer).scalar_subquery()
    paid = and_(
        Invoice.status == "PAID",
        Invoice.payment_checked_at.is_not(None),
        Invoice.received_amount >= Invoice.amount,
        Invoice.amount > 0,
        CustomerOrder.confirmed_at.is_not(None),
        CustomerOrder.invoice_amount == Invoice.amount,
        func.encode(func.sha256(Invoice.document), "hex") == Invoice.document_sha256,
        Invoice.snapshot["reference"].astext == Invoice.reference,
    )
    approved = and_(
        Customer.preview_status == "READY",
        WebsiteBuild.review["manual_approval"]["build_id"].as_integer() == WebsiteBuild.id,
        WebsiteBuild.review["manual_approval"]["commit"].astext
        == func.coalesce(WebsiteBuild.review["preview"]["publication_commit"].astext, WebsiteBuild.commit_sha),
        WebsiteBuild.review["manual_approval"]["approved_at"].astext.is_not(None),
    )
    category = case(
        (and_(paid, Customer.live.is_(True), Domain.tls_ready.is_(True)), "PAID_LIVE"),
        (and_(paid, WebsiteBuild.status == "PUSHED", ~func.coalesce(approved, False)), "PAID_WAITING_APPROVAL"),
        (paid, "PAID_IN_PROGRESS"),
        (or_(CustomerOrder.id.is_not(None), Invoice.id.is_not(None)), "INVOICE_REQUESTED"),
        (and_(Target.email_approved.is_(True), Target.consent_at.is_not(None), Target.telephone_status == "EMAIL_APPROVED"), "EMAIL_APPROVED"),
        else_="NO_CONSENT",
    ).label("category")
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


def customer_record(row):
    customer, target, order, invoice, domain, category = row
    approval = None
    if category == "PAID_WAITING_APPROVAL":
        with suppress(PublicationUnavailable):
            approval = review_context(customer.slug)[0]
    return {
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
        "customer_url": f"https://kunden.bievjucs-websites.de/customer/{customer.access_code}",
        "preview_url": f"https://{customer.slug}.bievjucs-websites.de",
        "approval": approval,
        "documents": customer_documents(customer),
    }


def list_customer_inventory():
    page, size = requested_page()
    category = request.args.get("category")
    search = request.args.get("search", "").strip()
    if category and category not in customer_categories or len(search) > 200:
        abort(400, "Ungültiger Kundenfilter")
    query, workflow = customer_query()
    if category:
        query = query.where(workflow == category)
    if search:
        columns = [Customer.access_code, Customer.slug, Target.contact_person, Target.email, Target.phone_number, Domain.hostname]
        query = query.where(or_(*(column.icontains(search, autoescape=True) for column in columns)))
    total = database.session.scalar(select(func.count()).select_from(query.subquery()))
    rows = database.session.execute(query.order_by(Customer.id.desc()).offset((page - 1) * size).limit(size))
    return {"items": [customer_record(row) for row in rows], "total": total}
