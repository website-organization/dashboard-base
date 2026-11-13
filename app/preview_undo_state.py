import hashlib
import json
import secrets

from flask import current_app
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy import select

from app.agent_context import build_context
from app.database import database
from app.models import PortalAcceptance, WebsiteBuild
from app.preview_requirements import required_build_checks


def undo_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="portal-preview-undo-v1")


def previous_demo(build):
    previous = database.session.scalar(
        select(WebsiteBuild)
        .where(WebsiteBuild.customer_id == build.customer_id, WebsiteBuild.id < build.id, WebsiteBuild.status == "PUSHED")
        .order_by(WebsiteBuild.id.desc())
        .limit(1)
    )
    if not previous or not previous.commit_sha or not (previous.review or {}).get("source_tree"):
        return None
    if any(previous.review.get("checks", {}).get(name) != "PASSED" for name in required_build_checks(previous)):
        return None
    return previous


def undo_source(candidate):
    if not candidate:
        return None
    build = database.session.get(WebsiteBuild, candidate["build_id"])
    review = build.review or {}
    accepted = database.session.scalar(select(PortalAcceptance.id).where(PortalAcceptance.build_id == build.id))
    if not build.update_request_id or accepted or review.get("undo") or review.get("recovery") or not review.get("base_sha"):
        return None
    return previous_demo(build)


def undo_token(candidate):
    return undo_serializer().dumps(candidate) if undo_source(candidate) else None


def undo_key(selected):
    return hashlib.sha256(("demo-undo:" + json.dumps(selected, sort_keys=True, ensure_ascii=True)).encode()).hexdigest()[:32]


def initialize_undo(original, previous):
    def initialize(record, update):
        build = WebsiteBuild(customer_id=original.customer_id, update_request_id=update.id)
        database.session.add(build)
        database.session.flush()
        _, brief = build_context({"build_id": build.id})
        token = secrets.token_hex(16)
        build.review = {
            "version": 1,
            "request": hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest(),
            "token": token,
            "stage": "PENDING",
            "undo": {"build_id": original.id, "previous_build_id": previous.id, "request_id": record.id},
            "recovery": {
                "state": "RESTORING",
                "token": token,
                "base_sha": original.review["base_sha"],
                "rejected_commit": original.commit_sha,
                "rejected_tree": original.review["source_tree"],
            },
        }

    return initialize
