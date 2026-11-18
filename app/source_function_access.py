import re
from datetime import UTC, datetime, timedelta

from flask import current_app
from itsdangerous import BadSignature, URLSafeSerializer
from sqlalchemy import select

from app.customer_access import customer_consent
from app.database import database
from app.demo_access import preview_identity
from app.models import WebsiteBuild, WebsiteFormBackend
from app.website_form_transfer import source_fingerprint


def function_access_serializer():
    return URLSafeSerializer(current_app.secret_key, salt="source-function-preview-v1")


def function_access_value(build_id, customer, publication, current, source_sha256, form_backend=None):
    return {
        "build_id": build_id,
        "task_id": current["id"],
        "expires_at": current["expires_at"],
        "payload_sha256": current["payload_sha256"],
        "source_sha256": source_sha256,
        "slug": customer.slug,
        "identity": preview_identity(customer),
        **({"form_backend": form_backend} if form_backend is not None else {}),
        **{name: publication[name] for name in ["commit", "sequence", "source_tree"]},
    }


def source_function_authorization(build, customer, publication, current):
    if build.customer_id != customer.id or not customer_consent(customer):
        raise ValueError("Automatischer Prüfzugang benötigt die aktuelle Einwilligung des zugeordneten Kunden")
    source_sha256 = build.review["function_planning"]["source_sha256"]
    backend = database.session.get(WebsiteFormBackend, build.id) if build.review.get("form_backend_id") == build.id else None
    form = None
    if backend is not None:
        if not backend.enabled or backend.source_sha256 != source_fingerprint(build.review["source"]):
            raise ValueError("Automatischer Formular-Lesezugriff benötigt die unveränderte freigegebene Quelle")
        form = {"build_id": backend.build_id, "version": backend.version, "source_sha256": backend.source_sha256}
    value = function_access_value(build.id, customer, publication, current, source_sha256, form)
    return "Functions " + function_access_serializer().dumps(value)


def valid_source_function_authorization(customer, publication, token, form_backend=None):
    if not isinstance(token, str) or not 0 < len(token) <= 2000 or not customer_consent(customer):
        return False
    try:
        value = function_access_serializer().loads(token)
    except BadSignature:
        return False
    if not isinstance(value, dict) or type(value.get("build_id")) is not int or not 0 < value["build_id"] < 2147483648:
        return False
    form = value.get("form_backend")
    if form is not None and (
        not isinstance(form, dict)
        or set(form) != {"build_id", "version", "source_sha256"}
        or type(form["build_id"]) is not int
        or form["build_id"] != value["build_id"]
        or type(form["version"]) is not int
        or not 1 <= form["version"] <= 2147483647
        or not isinstance(form["source_sha256"], str)
        or not re.fullmatch(r"[a-f0-9]{64}", form["source_sha256"])
    ):
        return False
    if form_backend is not None:
        expected = {"build_id": form_backend.build_id, "version": form_backend.version, "source_sha256": form_backend.source_sha256}
        if form != expected or form_backend.build_id != value["build_id"]:
            return False
    if not isinstance(value.get("task_id"), str) or not re.fullmatch(r"[a-f0-9]{32}", value["task_id"]):
        return False
    if any(not isinstance(value.get(name), str) or not re.fullmatch(r"[a-f0-9]{64}", value[name]) for name in ["source_sha256", "payload_sha256"]):
        return False
    try:
        expires = datetime.fromisoformat(value["expires_at"])
        now = datetime.now(UTC)
        if expires.tzinfo is None or not now < expires <= now + timedelta(minutes=15):
            return False
        current = {"id": value["task_id"], "expires_at": value["expires_at"], "payload_sha256": value["payload_sha256"]}
        if value != function_access_value(value["build_id"], customer, publication, current, value["source_sha256"], form):
            return False
    except (KeyError, TypeError, ValueError):
        return False
    execution = WebsiteBuild.review["function_execution"]
    selected = select(WebsiteBuild.id).where(
        WebsiteBuild.id == value["build_id"],
        WebsiteBuild.customer_id == customer.id,
        WebsiteBuild.update_request_id.is_(None),
        WebsiteBuild.status == "PUSHED",
        WebsiteBuild.review["source_function_policy"].astext == "1",
        WebsiteBuild.review["source_tree"].astext == publication["source_tree"],
        WebsiteBuild.review["function_planning"]["source_sha256"].astext == value["source_sha256"],
        execution["current"]["id"].astext == value["task_id"],
        execution["current"]["expires_at"].astext == value["expires_at"],
        execution["current"]["payload_sha256"].astext == value["payload_sha256"],
        execution["identity"]["commit"].astext == publication["commit"],
        execution["identity"]["sequence"].astext == str(publication["sequence"]),
    )
    return database.session.scalar(selected) == value["build_id"]
