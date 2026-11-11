from flask import current_app
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy import select

from app.database import database
from app.demo_access import demo_accessible, preview_identity
from app.models import WebsiteHealth
from app.portal_access import updates_available
from app.preview_address import preview_url
from app.preview_approval_state import latest_build
from app.preview_requirements import build_review_error
from app.website_artifact import export_publication
from app.website_health import health_record
from app.website_publication import PublicationUnavailable, published_website


def acceptance_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="portal-preview-acceptance-v1")


def preview_candidate(customer):
    from app.demo_preparation import active_demo_jobs

    try:
        if active_demo_jobs(customer):
            return None
        publication = published_website(customer.slug)
        build = latest_build(customer)
        if not publication or build_review_error(build, publication) or not demo_accessible(customer, publication):
            return None
        if not updates_available(customer):
            return None
        health = database.session.scalar(select(WebsiteHealth).where(WebsiteHealth.slug == customer.slug, WebsiteHealth.mode == "preview"))
        checked = health_record(health, publication, preview_url(customer.slug))
        if checked["status"] != "PASSED" or checked["stale"]:
            return None
        artifact = export_publication(publication)
        return {
            "customer_id": customer.id,
            "identity": preview_identity(customer),
            "build_id": build.id,
            "publication": publication,
            "artifact": artifact,
        }
    except (PublicationUnavailable, OSError, ValueError):
        return None


def candidate_token(candidate):
    return acceptance_serializer().dumps(candidate) if candidate else None
