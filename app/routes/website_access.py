import re

from flask import Blueprint, Response, request
from sqlalchemy import select

from app.database import database
from app.demo_access import demo_accessible, matches_customer_password, valid_preview_session
from app.domain_access import authorize_domain
from app.models import Customer
from app.preview_health_access import valid_health_authorization
from app.source_function_access import valid_source_function_authorization
from app.website_inspection_access import valid_inspection_authorization
from app.website_publication import PublicationUnavailable, published_website
from app.website_release_access import release_access
from app.working_preview import working_candidate
from app.working_preview_session import valid_working_session

website_access = Blueprint("website_access", __name__, url_prefix="/api")


@website_access.get("/website/authorize")
def authorize():
    slug = request.headers.get("X-Website-Slug", "")
    if request.headers.get("X-Website-Mode") == "production":
        return authorize_domain(request.headers.get("X-Website-Host", ""), slug, request.headers.get("Authorization", ""))
    if len(slug) > 80 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        return Response(status=403)
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
    scheme, _, value = request.headers.get("Authorization", "").partition(" ")
    inspection = request.cookies.get("iteration_inspection", "")
    if scheme == "Inspection" or inspection:
        candidate = working_candidate(customer) if customer else None
        token = value if scheme == "Inspection" else inspection
        return release_access(candidate) if valid_inspection_authorization(customer, candidate, token) else Response(status=403)
    working = request.cookies.get("working_preview", "")
    if working:
        candidate = working_candidate(customer) if customer else None
        return release_access(candidate) if valid_working_session(customer, candidate, working) else Response(status=401)
    try:
        publication = published_website(slug)
    except PublicationUnavailable:
        return Response(status=403)
    if not demo_accessible(customer, publication):
        return Response(status=403)
    if scheme == "Health" and valid_health_authorization(customer, publication, value):
        return release_access(publication)
    if scheme == "Functions" and valid_source_function_authorization(customer, publication, value):
        return release_access(publication)
    if scheme == "Bearer" and matches_customer_password(customer, value):
        return release_access(publication)
    if valid_preview_session(customer, request.cookies.get("website_preview", "")):
        return release_access(publication)
    return Response(status=401)
