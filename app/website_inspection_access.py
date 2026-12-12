from datetime import UTC, datetime, timedelta

from flask import current_app
from itsdangerous import BadData, URLSafeSerializer

from app.customer_access import customer_consent
from app.database import database
from app.demo_access import preview_identity
from app.models import WebsiteBuild


def inspection_access_serializer():
    return URLSafeSerializer(current_app.secret_key, salt="website-iteration-inspection-v1")


def inspection_authorization(progress, customer, task):
    if not customer_consent(customer):
        raise ValueError("Vorschauprüfung benötigt die aktuelle Einwilligung des Kunden")
    value = {
        "build_id": progress.build_id,
        "round": progress.state["pipeline"]["round"],
        "task_id": task["id"],
        "expires_at": task["expires_at"],
        "slug": customer.slug,
        "identity": preview_identity(customer),
    }
    return "Inspection " + inspection_access_serializer().dumps(value)


def valid_inspection_authorization(customer, publication, token):
    if not customer or not publication or publication.get("mode") != "LIVE" or not customer_consent(customer):
        return False
    if not isinstance(token, str) or not 0 < len(token) <= 2000:
        return False
    try:
        value = inspection_access_serializer().loads(token)
        if not isinstance(value, dict) or type(value.get("build_id")) is not int:
            return False
        build = database.session.get(WebsiteBuild, value["build_id"])
        if not build or build.customer_id != customer.id or build.id != publication["build_id"]:
            return False
        review = build.review_summary or {}
        pipeline = review.get("iteration_inspection", {})
        current = pipeline.get("current") or {}
        if expiry := pipeline.get("active", {}).get(value.get("task_id")):
            current = {"id": value["task_id"], "expires_at": expiry}
        now = datetime.now(UTC)
        expires = datetime.fromisoformat(value["expires_at"])
        expected = {
            "build_id": build.id,
            "round": pipeline.get("round"),
            "task_id": current.get("id"),
            "expires_at": current.get("expires_at"),
            "slug": customer.slug,
            "identity": preview_identity(customer),
        }
        return bool(
            review.get("independent_website")
            and pipeline.get("phase") == 4
            and pipeline.get("status") == "RUNNING"
            and current
            and expires.tzinfo
            and now < expires <= now + timedelta(minutes=15)
            and value == expected
        )
    except (BadData, KeyError, TypeError, ValueError):
        return False
