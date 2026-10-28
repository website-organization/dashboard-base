import secrets

from flask import abort, current_app, session
from itsdangerous import BadSignature, URLSafeTimedSerializer


def domain_form_token(customer_id, version):
    nonce = session.setdefault("customer_domain_nonce", secrets.token_urlsafe(32))
    return URLSafeTimedSerializer(current_app.secret_key, salt="customer-domain-v1").dumps(
        {"customer_id": customer_id, "version": version, "nonce": nonce}
    )


def verify_domain_form(customer_id, value):
    token = value.get("confirmation_token")
    if not isinstance(token, str) or not token or len(token) > 2000:
        abort(403, "Domainbestätigung fehlt")
    try:
        confirmed = URLSafeTimedSerializer(current_app.secret_key, salt="customer-domain-v1").loads(token, max_age=1800)
    except BadSignature:
        abort(403, "Domainbestätigung ist abgelaufen oder ungültig; bitte neu laden")
    if (
        type(value.get("version")) is not int
        or value["version"] < 0
        or confirmed != {"customer_id": customer_id, "version": value["version"], "nonce": session.get("customer_domain_nonce")}
        or not session.get("customer_domain_nonce")
    ):
        abort(403, "Domainbestätigung gehört nicht zu dieser Kundensitzung und Version")
