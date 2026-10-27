import base64
import hmac
import re

from flask import Blueprint, Response, request
from sqlalchemy import select

from app.database import database
from app.models import Customer, Domain, Invoice
from app.preview_approval_state import preview_ready
from app.preview_review import review_available, valid_review_access
from app.website_publication import PublicationUnavailable, published_website
from app.website_release_access import release_access

website_access = Blueprint("website_access", __name__, url_prefix="/api")


@website_access.get("/website/authorize")
def authorize():
    slug = request.headers.get("X-Website-Slug", "")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        return Response(status=403)
    try:
        publication = published_website(slug)
    except PublicationUnavailable:
        return Response(status=403)
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
    if request.headers.get("X-Website-Mode") == "production":
        domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id)) if customer else None
        invoice = database.session.scalar(select(Invoice).where(Invoice.customer_id == customer.id)) if customer else None
        allowed = bool(
            customer
            and customer.live
            and domain
            and domain.dns_ready
            and domain.tls_ready
            and domain.hostname == request.headers.get("X-Website-Host")
            and invoice
            and invoice.status == "PAID"
        )
        return release_access(publication, production=True) if allowed else Response(status=403)
    header = request.headers.get("Authorization", "")
    try:
        scheme, encoded = header.split(" ", 1)
        if scheme.lower() != "basic":
            raise ValueError("Basic erforderlich")
        username, password = base64.b64decode(encoded, validate=True).decode().split(":", 1)
    except (ValueError, UnicodeDecodeError, IndexError):
        if not (customer and customer.preview_status == "READY") and not review_available(slug):
            return Response(status=403)
        return Response(status=401, headers={"WWW-Authenticate": 'Basic realm="Website-Vorschau", charset="UTF-8"'})
    if username == "review" and valid_review_access(slug, password, publication):
        return release_access(publication)
    if not preview_ready(customer, publication):
        return Response(status=403)
    return release_access(publication) if hmac.compare_digest(password.encode(), customer.id.encode()) else Response(status=403)
