from flask import Blueprint, abort, redirect, render_template, request, url_for

from app.database import database
from app.models import BillingSettings

public_pages = Blueprint("public_pages", __name__)


@public_pages.get("/")
def home():
    public = request.host.split(":", 1)[0] in {"bievjucs-websites.de", "www.bievjucs-websites.de"}
    if public:
        return render_template("public-home.html", operator=operator_details())
    return redirect(url_for("customer_portal.index"), code=303)


def operator_details():
    settings = database.session.get(BillingSettings, 1)
    if settings is None:
        abort(503, "Anbieterangaben sind noch nicht eingerichtet")
    fields = ("company_name", "street_name", "house_number", "postal_code", "city", "country_name", "email")
    return {field: settings.profile.get(field, "") for field in fields}


@public_pages.get("/info")
def information():
    return public_document("public-information.html")


@public_pages.get("/datenschutz")
def privacy():
    return public_document("public-privacy.html")


@public_pages.get("/kontakt")
def contact():
    return public_document("public-contact.html")


def public_document(template):
    host = request.host.split(":", 1)[0].lower()
    if host in {"kunden.bievjucs-websites.de", "www.bievjucs-websites.de"}:
        return redirect("https://bievjucs-websites.de" + request.full_path.removesuffix("?"), code=308)
    return render_template(template, operator=operator_details())


@public_pages.after_request
def protect_page(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'self'; img-src 'self'; media-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    response.headers["X-Frame-Options"] = "DENY"
    return response
