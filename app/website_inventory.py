from sqlalchemy import func, select

from app.customer_access import customer_access_allowed
from app.database import database
from app.demo_inventory import demo_inventory_fields
from app.domain_publication import live_publication
from app.hosting_inventory import hosting_inventory_fields
from app.models import Customer, Domain, Invoice, Job, Target, WebsiteBuild, WebsiteHealth
from app.preview_approval_state import preview_ready, previously_approved
from app.website_health import health_record, production_url
from app.website_inventory_state import publication_status
from app.website_publication import PublicationUnavailable, publication_slugs, published_website


def customer_websites():
    latest = (
        select(WebsiteBuild.customer_id, func.max(WebsiteBuild.id).label("build_id"))
        .where(WebsiteBuild.status != "UNCHANGED")
        .group_by(WebsiteBuild.customer_id)
        .subquery()
    )
    query = (
        select(Customer, Target, Domain, Invoice, WebsiteBuild)
        .select_from(Customer)
        .join(Target, Target.id == Customer.target_id)
        .outerjoin(Domain, Domain.customer_id == Customer.id)
        .outerjoin(Invoice, Invoice.customer_id == Customer.id)
        .outerjoin(latest, latest.c.customer_id == Customer.id)
        .outerjoin(WebsiteBuild, WebsiteBuild.id == latest.c.build_id)
    )
    return {customer.slug: (customer, target, domain, invoice, build) for customer, target, domain, invoice, build in database.session.execute(query)}


def website_inventory():
    customers = customer_websites()
    try:
        slugs = set(publication_slugs()) | set(customers)
    except PublicationUnavailable:
        if not customers:
            raise
        slugs = set(customers)
    health = {}
    for record in database.session.scalars(select(WebsiteHealth)):
        if record.slug not in health or (record.checked_at, record.id) > (health[record.slug].checked_at, health[record.slug].id):
            health[record.slug] = record
    failures = {
        job.payload.get("build_id")
        for job in database.session.scalars(select(Job).where(Job.kind.in_(["BUILD", "PREVIEW"]), Job.status == "FAILED"))
        if isinstance(job.payload, dict) and type(job.payload.get("build_id")) is int
    }
    update_failures = {
        job.payload.get("update_request_id")
        for job in database.session.scalars(select(Job).where(Job.kind == "UPDATE", Job.status == "FAILED"))
        if isinstance(job.payload, dict) and type(job.payload.get("update_request_id")) is int
    }
    failures.update(database.session.scalars(select(WebsiteBuild.id).where(WebsiteBuild.update_request_id.in_(update_failures))))
    records = []
    for slug in sorted(slugs):
        customer, target, domain, invoice, build = customers.get(slug, (None,) * 5)
        if customer and not customer_access_allowed(customer):
            continue
        error, publication = None, None
        try:
            publication = published_website(slug)
        except PublicationUnavailable as failure:
            error = str(failure)
        live = production_url(customer, domain, invoice)
        live_version = None
        if live:
            try:
                live_version = live_publication(slug)
                if not live_version:
                    error = "Produktive Website-Version ist nicht verfügbar."
            except PublicationUnavailable as failure:
                error = str(failure)
        mode = "LIVE" if live else "PREVIEW" if customer and publication else "DEMO" if publication else "UNPUBLISHED"
        status, error = publication_status(publication, customer, build, bool(build and build.id in failures), error)
        lifecycle = demo_inventory_fields(customer, publication)
        if lifecycle["demo_lifecycle_status"] == "EXPIRED":
            status = "EXPIRED"
        if customer and customer.demo_retired_at and not publication:
            status, error = ("EXPIRED" if customer.preview_status == "EXPIRED" else "RETIRED"), None
        if live:
            if not live_version:
                status = "FAILED"
            elif not publication:
                status, error = "LIVE", None
            elif status in {"READY", "REVIEW_PENDING", "PUBLISHED"}:
                status = "LIVE"
        health_mode = "production" if live else "preview"
        preview = "https://vorschau." + slug + ".bievjucs-websites.de"
        latest_health = health.get(slug)
        ready = preview_ready(customer, publication, build)
        displayed = live_version if live else publication
        result = health_record(latest_health, displayed, live or preview)
        if latest_health and latest_health.mode != health_mode:
            result["stale"] = True
        records.append(
            {
                "slug": slug,
                "name": target.contact_person if target and target.contact_person else slug,
                "mode": mode,
                "publication_status": status,
                "preview_status": "REVIEW_PENDING"
                if customer and customer.preview_status == "READY" and not ready
                else customer.preview_status
                if customer
                else None,
                "preview_url": preview if publication else None,
                "production_url": live,
                "domain": domain.hostname if domain else None,
                "customer_id": customer.access_code if customer else None,
                **lifecycle,
                **hosting_inventory_fields(customer),
                "customer_url": f"https://kunden.bievjucs-websites.de/customer/{customer.access_code}"
                if customer and (ready or customer.order_confirmed_at or invoice or previously_approved(customer))
                else None,
                "commit": displayed["commit"] if displayed else None,
                "published_at": displayed["published_at"] if displayed else None,
                "live_published_at": domain.live_published_at.isoformat() if domain and domain.live_published_at else None,
                "build_status": build.status if build else None,
                "error": error,
                "health_mode": health_mode,
                "last_health_mode": latest_health.mode if latest_health else None,
                "health": result,
            }
        )
    return records
