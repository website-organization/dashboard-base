from flask import Blueprint, Response, abort, redirect, request
from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.database import database
from app.models import WebsiteFormMessage
from app.queue import enqueue
from app.website_form_access import form_access, form_rate
from app.website_form_challenge import challenge_cookie, create_challenge, read_challenge
from app.website_form_fields import form_fields
from app.website_form_input import supplied_form_fields
from app.website_form_response import form_response, requested_language
from app.website_form_transfer import form_path
from app.website_form_verification import verify_form_submission

website_forms = Blueprint("website_forms", __name__, url_prefix="/api/website/forms")


@website_forms.errorhandler(HTTPException)
def form_error(error):
    database.session.rollback()
    return form_response(requested_language(), error.code or 500)


@website_forms.get("/<int:identifier>/<key>/challenge.png")
def challenge(identifier, key):
    backend, _, publication, identity = form_access(identifier, key)
    form_rate(identifier, identity, "challenge", 12)
    image, token, answer = create_challenge(backend, key, publication, identity)
    response = Response(image, content_type="image/png")
    if request.headers.get("Authorization", "").startswith(("Functions ", "Inspection ")):
        response.headers["X-Website-Form-Verification-Code"] = answer
    response.set_cookie(challenge_cookie(key), token, secure=True, httponly=True, samesite="Strict", max_age=600, path=form_path(identifier, key))
    return response


@website_forms.post("/<int:identifier>/<key>")
def submit(identifier, key):
    backend, _, publication, identity = form_access(identifier, key)
    form_rate(identifier, identity, "submit", 5)
    supplied = supplied_form_fields()
    value = read_challenge(backend, key, publication, identity, supplied)
    database.session.refresh(backend, with_for_update=True)
    existing = database.session.scalar(select(WebsiteFormMessage).where(WebsiteFormMessage.nonce == value["nonce"]))
    if existing is None:
        fields = form_fields(backend.contracts[key]["form"], supplied)
        existing = WebsiteFormMessage(backend_id=identifier, form_key=key, nonce=value["nonce"], fields=fields, recipient=backend.preview_recipient)
        database.session.add(existing)
        database.session.flush()
        enqueue("WEBSITE_FORM_MAIL", "website-form:" + value["nonce"], {"message_id": existing.id})
        database.session.commit()
    return redirect(form_path(identifier, key) + "/receipt/" + existing.nonce, code=303)


@website_forms.post("/<int:identifier>/<key>/verify")
def verify(identifier, key):
    return verify_form_submission(identifier, key)


@website_forms.get("/<int:identifier>/<key>/receipt/<nonce>")
def receipt(identifier, key, nonce):
    form_access(identifier, key)
    message = database.session.scalar(
        select(WebsiteFormMessage).where(
            WebsiteFormMessage.backend_id == identifier, WebsiteFormMessage.form_key == key, WebsiteFormMessage.nonce == nonce
        )
    )
    if message is None:
        abort(404)
    return form_response(requested_language())
