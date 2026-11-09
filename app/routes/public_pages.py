from flask import Blueprint, abort, redirect, render_template, request, url_for

from app.database import database
from app.models import BillingSettings

public_pages = Blueprint("public_pages", __name__)


@public_pages.get("/")
def home():
    public = request.host.split(":", 1)[0] in {"bievjucs-websites.de", "www.bievjucs-websites.de"}
    endpoint = "public_pages.information" if public else "customer_portal.index"
    return redirect(url_for(endpoint), code=303)


def operator_details():
    settings = database.session.get(BillingSettings, 1)
    if settings is None:
        abort(503, "Anbieterangaben sind noch nicht eingerichtet")
    fields = ("company_name", "street_name", "house_number", "postal_code", "city", "country_name", "email")
    return {field: settings.profile.get(field, "") for field in fields}


@public_pages.get("/info")
def information():
    return render_template("public-information.html", operator=operator_details())


@public_pages.get("/datenschutz")
def privacy():
    return render_template("public-privacy.html", operator=operator_details())


@public_pages.after_request
def protect_page(response):
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
    response.headers["X-Frame-Options"] = "DENY"
    return response
