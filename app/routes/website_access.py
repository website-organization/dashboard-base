import base64
import hmac
import re

from flask import Blueprint, Response, request
from sqlalchemy import select

from app.database import database
from app.domain_access import authorize_domain
from app.models import Customer
from app.preview_approval_state import preview_ready
from app.preview_review import review_available, valid_review_access
from app.website_publication import PublicationUnavailable, published_website
from app.website_release_access import release_access

website_access = Blueprint("website_access", __name__, url_prefix="/api")


@website_access.get("/website/authorize")
def authorize():
    slug = request.headers.get("X-Website-Slug", "")
    if request.headers.get("X-Website-Mode") == "production":
        return authorize_domain(request.headers.get("X-Website-Host", ""), slug, request.headers.get("Authorization", ""))
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        return Response(status=403)
    try:
        publication = published_website(slug)
    except PublicationUnavailable:
        return Response(status=403)
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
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
