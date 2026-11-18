import re
from datetime import UTC, datetime, timedelta

from flask import current_app
from itsdangerous import BadSignature, URLSafeSerializer
from sqlalchemy import select

from app.customer_access import customer_consent
from app.database import database
from app.demo_access import preview_identity
from app.models import WebsiteBuild


def function_access_serializer():
    return URLSafeSerializer(current_app.secret_key, salt="source-function-preview-v1")


def function_access_value(build_id, customer, publication, current, source_sha256):
    return {
        "build_id": build_id,
        "task_id": current["id"],
        "expires_at": current["expires_at"],
        "payload_sha256": current["payload_sha256"],
        "source_sha256": source_sha256,
        "slug": customer.slug,
        "identity": preview_identity(customer),
        **{name: publication[name] for name in ["commit", "sequence", "source_tree"]},
    }


def source_function_authorization(build, customer, publication, current):
    if build.customer_id != customer.id or not customer_consent(customer):
        raise ValueError("Automatischer Prüfzugang benötigt die aktuelle Einwilligung des zugeordneten Kunden")
    source_sha256 = build.review["function_planning"]["source_sha256"]
    return "Functions " + function_access_serializer().dumps(function_access_value(build.id, customer, publication, current, source_sha256))


def valid_source_function_authorization(customer, publication, token):
    if not isinstance(token, str) or not 0 < len(token) <= 2000 or not customer_consent(customer):
        return False
    try:
        value = function_access_serializer().loads(token)
    except BadSignature:
        return False
    if not isinstance(value, dict) or type(value.get("build_id")) is not int or not 0 < value["build_id"] < 2147483648:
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
        if value != function_access_value(value["build_id"], customer, publication, current, value["source_sha256"]):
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
