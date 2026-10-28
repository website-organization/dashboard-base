from datetime import UTC, datetime

from flask import Blueprint, abort, g, jsonify
from sqlalchemy import func, select

from app.access import require_role
from app.build_creation import request_build
from app.database import database
from app.models import AuditLog, Customer, Invoice, LeadAssignment, Target, User
from app.requests import json_body
from app.serialization import target_joins, target_record

leads = Blueprint("leads", __name__, url_prefix="/api")


def lock_freelancer():
    user = database.session.scalar(select(User).where(User.id == g.user.id).with_for_update().execution_options(populate_existing=True))
    if user is None or user.role != "FREELANCER":
        abort(403, "Freelancer-Zugriff erforderlich")


def open_lead_count():
    return database.session.scalar(
        select(func.count())
        .select_from(LeadAssignment)
        .join(Target)
        .where(LeadAssignment.freelancer_id == g.user.id, Target.telephone_status == "NOT_CALLED")
    )


@leads.get("/leads")
@require_role("FREELANCER")
def list_leads():
    query = target_joins(select(Target, LeadAssignment, Customer, Invoice)).where(LeadAssignment.freelancer_id == g.user.id)
    rows = database.session.execute(query.order_by(Target.id)).all()
    return jsonify([target_record(*row) for row in rows])


@leads.post("/leads/reserve")
@require_role("FREELANCER")
def reserve_leads():
    lock_freelancer()
    available = select(Target).where(
        Target.telephone_status == "NOT_CALLED", ~select(LeadAssignment.id).where(LeadAssignment.target_id == Target.id).exists()
    )
    selected = database.session.scalars(available.limit(max(0, 10 - open_lead_count())).with_for_update(skip_locked=True, of=Target)).all()
    database.session.add_all([LeadAssignment(target_id=target.id, freelancer_id=g.user.id) for target in selected])
    database.session.commit()
    return jsonify(reserved=len(selected))


@leads.post("/leads/<int:target_id>/status")
@require_role("FREELANCER")
def change_status(target_id):
    lock_freelancer()
    target = database.session.scalar(
        select(Target).join(LeadAssignment).where(Target.id == target_id, LeadAssignment.freelancer_id == g.user.id).with_for_update(of=Target)
    )
    if not target:
        abort(404, "Lead nicht zugewiesen")
    body = json_body({"status", "consent", "media_consent"})
    status = body.get("status")
    if not isinstance(status, str) or status not in {"NOT_CALLED", "EMAIL_APPROVED", "REJECTED", "UNREACHABLE", "NOT_SUITABLE"}:
        abort(400, "Ungültiger Status")
    if status == "NOT_CALLED" and target.telephone_status != "NOT_CALLED" and open_lead_count() >= 10:
        abort(409, "Bereits zehn offene Kontakte zugewiesen; zuerst einen offenen Kontakt bearbeiten")
    if status == "EMAIL_APPROVED":
        media_consent = body.get("media_consent")
        if body.get("consent") is not True or not isinstance(media_consent, str) or not media_consent.strip() or len(media_consent) > 4000:
            abort(400, "Zustimmung und Medienumfang erforderlich")
        if not target.email_approved:
            target.consent_at = datetime.now(UTC)
        target.email_approved = True
        target.media_consent = media_consent
    else:
        target.email_approved = False
    target.telephone_status = status
    if status == "EMAIL_APPROVED":
        request_build(target)
    database.session.add(AuditLog(actor_id=g.user.id, action="LEAD_STATUS", entity=f"{target.id}:{status}"))
    database.session.commit()
    return jsonify(status=status)
