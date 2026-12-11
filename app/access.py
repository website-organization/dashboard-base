import hmac
from functools import wraps

from flask import abort, g, request, session

from app.database import database
from app.models import User


def require_role(*roles):
    def decorate(function):
        @wraps(function)
        def secured(*arguments, **keywords):
            user = database.session.get(User, session.get("user_id")) if session.get("user_id") else None
            if not user:
                abort(401, "Anmeldung erforderlich")
            if roles and user.role not in roles:
                abort(403, "Zugriff verweigert")
            g.user = user
            return function(*arguments, **keywords)

        return secured

    return decorate


def protect_request():
    if request.method in {"GET", "HEAD", "OPTIONS"} or request.endpoint == "customer_forms.submit":
        return
    origin = request.headers.get("Origin")
    if origin and origin.rstrip("/") != request.host_url.rstrip("/"):
        abort(403, "Fremde Herkunft")
    supplied, expected = request.headers.get("X-CSRF-Token", ""), session.get("csrf_token")
    if (
        session.get("user_id")
        and request.blueprint not in {"customer_pages", "customer_portal", "portal_review", "mobile_viewer"}
        and (
            not isinstance(expected, str)
            or not expected
            or not expected.isascii()
            or not supplied.isascii()
            or not hmac.compare_digest(supplied, expected)
        )
    ):
        abort(403, "Ungültiger CSRF-Token")
