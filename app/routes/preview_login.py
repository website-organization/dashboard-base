import hmac
import re
import secrets

from flask import Blueprint, abort, make_response, redirect, render_template, request, session
from itsdangerous import BadSignature
from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.database import database
from app.demo_access import demo_accessible, matches_customer_password, preview_serializer, preview_session
from app.models import Customer
from app.portal_review_access import login_reviewer
from app.preview_address import preview_hostname
from app.website_publication import PublicationUnavailable, published_website

preview_login = Blueprint("preview_login", __name__)


def valid_preview_form(slug, token):
    if not isinstance(token, str) or len(token) > 2000:
        return False
    try:
        signed = preview_serializer().loads(token, max_age=900)
    except BadSignature:
        return False
    return isinstance(signed, dict) and signed.get("slug") == slug and isinstance(signed.get("nonce"), str)


@preview_login.route("/preview/login", methods=["GET", "POST"])
def login():
    slug = request.headers.get("X-Website-Slug", "")
    if len(slug) > 63 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        abort(404)
    if request.host not in {slug + ".bievjucs-websites.de", preview_hostname(slug)} or request.scheme != "https":
        abort(403)
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
    try:
        publication = published_website(slug)
    except PublicationUnavailable:
        publication = None
    if not demo_accessible(customer, publication):
        return render_template("preview-login.html", available=False), 403
    error, cookie, status = None, request.cookies.get("preview_form", ""), 401
    if request.method == "POST":
        token = request.form.get("confirmation", "")
        valid = hmac.compare_digest(token.encode(), cookie.encode()) and valid_preview_form(slug, token)
        if not valid:
            abort(403, "Anmeldung abgelaufen; bitte die Vorschau neu öffnen")
        password, reviewer_id = request.form.get("password", ""), None
        authorized = matches_customer_password(customer, password)
        if not authorized and len(password) == 12:
            try:
                reviewer_id = login_reviewer(password).id
                authorized = True
            except HTTPException as failure:
                error, status = failure.description, failure.code
        if authorized:
            response = redirect("/", code=303)
            response.delete_cookie("working_preview", secure=True, httponly=True, samesite="Lax")
            response.set_cookie(
                "website_preview",
                preview_session(customer, reviewer_id, session.get("portal_reviewer_version")),
                max_age=3600 if reviewer_id else 14 * 86400,
                secure=True,
                httponly=True,
                samesite="Strict",
            )
            response.delete_cookie("preview_form", secure=True, httponly=True, samesite="Strict")
            return response
        error = error or "Das Vorschaupasswort oder die Kundenkennung ist ungültig."
    token = cookie if valid_preview_form(slug, cookie) else preview_serializer().dumps({"slug": slug, "nonce": secrets.token_urlsafe(24)})
    response = make_response(render_template("preview-login.html", available=True, error=error, confirmation=token), status)
    response.set_cookie("preview_form", token, max_age=900, secure=True, httponly=True, samesite="Strict")
    return response
