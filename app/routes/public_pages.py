from flask import Blueprint, render_template

public_pages = Blueprint("public_pages", __name__)


@public_pages.get("/info")
def information():
    return render_template("public-information.html")


@public_pages.get("/datenschutz")
def privacy():
    return render_template("public-privacy.html")


@public_pages.after_request
def protect_page(response):
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
    response.headers["X-Frame-Options"] = "DENY"
    return response
