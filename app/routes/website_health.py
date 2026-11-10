from flask import Blueprint, abort, g, jsonify, request
from sqlalchemy import select

from app.access import require_role
from app.database import database
from app.domain_publication import live_publication
from app.models import Customer, WebsiteHealth
from app.preview_address import preview_url
from app.website_health import HealthAlreadyRunning, health_record, perform_health, production_address
from app.website_publication import PublicationUnavailable, published_website

website_health = Blueprint("website_health", __name__, url_prefix="/api")


@website_health.route("/websites/<slug>/health", methods=["GET", "POST"])
@require_role("ADMIN")
def website_check(slug):
    mode = request.args.get("mode", "preview")
    if mode not in {"preview", "production"}:
        abort(400, "Prüfmodus muss preview oder production sein")
    try:
        publication = live_publication(slug) if mode == "production" else published_website(slug)
        if not publication and not database.session.scalar(select(Customer.id).where(Customer.slug == slug)):
            abort(404, "Website fehlt")
        if request.method == "POST":
            record = perform_health(slug, mode, g.user.id)
            try:
                publication = live_publication(slug) if mode == "production" else published_website(slug)
            except PublicationUnavailable:
                publication = None
        else:
            record = database.session.scalar(select(WebsiteHealth).where(WebsiteHealth.slug == slug, WebsiteHealth.mode == mode))
        expected_url = production_address(slug) or "" if mode == "production" else preview_url(slug)
        return jsonify(health_record(record, publication, expected_url))
    except PublicationUnavailable as error:
        abort(503, str(error))
    except HealthAlreadyRunning as error:
        abort(409, str(error))
