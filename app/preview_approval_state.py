from sqlalchemy import or_, select

from app.build_review_metadata import build_review_metadata
from app.database import database
from app.demo_access import demo_accessible
from app.models import Customer, WebsiteBuild, WebsiteHealth
from app.preview_address import preview_url
from app.preview_requirements import build_review_error, manual_checks
from app.website_health import health_record
from app.website_publication import PublicationUnavailable, published_website


def latest_build(customer):
    query = select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id, WebsiteBuild.status != "UNCHANGED")
    return database.session.scalar(query.order_by(WebsiteBuild.id.desc()).limit(1))


def previously_approved(customer):
    approval = WebsiteBuild.review["manual_approval"]
    query = select(WebsiteBuild.id).where(
        WebsiteBuild.customer_id == customer.id,
        approval["approved_at"].astext.is_not(None),
        or_(approval["method"].astext == "BUTTON", approval["checks"] == dict.fromkeys(manual_checks, True)),
    )
    return database.session.scalar(query.limit(1)) is not None


def matches_approval(build, publication):
    if not build or not publication:
        return False
    approval = build_review_metadata(build).get("manual_approval", {})
    return bool(
        approval.get("commit") == publication["commit"]
        and approval.get("sequence") == publication["sequence"]
        and approval.get("build_id") == build.id
        and approval.get("approved_at")
        and type(approval.get("approved_by")) is int
        and (approval.get("method") == "BUTTON" or approval.get("checks") == dict.fromkeys(manual_checks, True))
        and build_review_error(build, publication) is None
    )


def preview_ready(customer, publication=None, build=None):
    if not customer or customer.preview_status != "READY":
        return False
    try:
        publication = publication or published_website(customer.slug)
    except PublicationUnavailable:
        return False
    return demo_accessible(customer, publication) and matches_approval(build or latest_build(customer), publication)


def review_context(slug, *, loaded=None):
    from app.demo_preparation import active_demo_jobs

    publication = published_website(slug)
    customer = loaded["customer"] if loaded is not None else database.session.scalar(select(Customer).where(Customer.slug == slug))
    build = loaded["build"] if loaded is not None else latest_build(customer) if customer else None
    reason = "Für diese Website ist noch kein Kunde zugeordnet." if not customer else build_review_error(build, publication)
    if customer and publication and not demo_accessible(customer, publication):
        reason = "Der Demo-Zugang ist abgelaufen oder nicht verfügbar."
    health = (
        loaded["health"]
        if loaded is not None
        else database.session.scalar(select(WebsiteHealth).where(WebsiteHealth.slug == slug, WebsiteHealth.mode == "preview"))
    )
    checked = health_record(health, publication, preview_url(slug))
    if not reason and (checked["status"] != "PASSED" or checked["stale"]):
        reason = "Ein erfolgreicher Healthcheck für diese veröffentlichte Vorschau fehlt."
    jobs = loaded["jobs"] if loaded is not None else active_demo_jobs(customer) if customer else []
    if jobs:
        reason = "Ein Website-Auftrag wird noch bearbeitet. Bitte den Abschluss abwarten."
    approved = preview_ready(customer, publication, build)
    saved = build_review_metadata(build).get("manual_approval", {}) if build else {}
    state = {
        "slug": slug,
        "customer_id": customer.access_code if customer else None,
        "build_id": build.id if build else None,
        "commit": publication["commit"] if publication else None,
        "sequence": publication["sequence"] if publication else None,
        "status": "APPROVED" if approved else "UNAVAILABLE" if reason else "REVIEW_REQUIRED",
        "can_approve": not reason and not approved,
        "reason": reason,
        "approved_at": saved.get("approved_at") if approved else None,
        "approved_by": saved.get("approved_by") if approved else None,
    }
    return state, customer, build, publication, checked
