from flask import Blueprint, abort, g, jsonify
from sqlalchemy import case, func, select

from app.access import require_role
from app.database import database
from app.lead_assignment import assigned_target, lock_freelancer, maximum_open_leads, open_lead_count
from app.lead_changes import lead_workflow, require_revision, save_lead_decision
from app.models import Customer, Invoice, LeadAssignment, LeadDecision, MockSite, Target
from app.requests import json_body
from app.serialization import target_joins, target_record

leads = Blueprint("leads", __name__, url_prefix="/api")


@leads.get("/leads")
@require_role("FREELANCER")
def list_leads():
    query = target_joins(select(Target, LeadAssignment, Customer, Invoice)).where(LeadAssignment.freelancer_id == g.user.id)
    deferred_order = select(func.max(LeadDecision.id)).where(LeadDecision.target_id == Target.id).correlate(Target).scalar_subquery()
    rows = database.session.execute(
        query.order_by(case((Target.telephone_status == "DEFERRED", 1), else_=0), deferred_order.asc().nullsfirst(), Target.id)
    ).all()
    return jsonify([target_record(*row, include_customer_code=False) for row in rows])


@leads.post("/leads/reserve")
@require_role("FREELANCER")
def reserve_leads():
    if database.session.scalar(select(MockSite.slug).where(MockSite.freelancer_id == g.user.id).limit(1)):
        return jsonify(reserved=0)
    lock_freelancer()
    available = select(Target).where(
        Target.telephone_status == "NOT_CALLED",
        ~select(LeadAssignment.id).where(LeadAssignment.target_id == Target.id).exists(),
        ~select(MockSite.slug).where(MockSite.target_id == Target.id).exists(),
    )
    selected = database.session.scalars(
        available.limit(max(0, maximum_open_leads - open_lead_count())).with_for_update(skip_locked=True, of=Target)
    ).all()
    database.session.add_all([LeadAssignment(target_id=target.id, freelancer_id=g.user.id) for target in selected])
    database.session.commit()
    return jsonify(reserved=len(selected))


@leads.post("/leads/<int:target_id>/status")
@require_role("FREELANCER")
def change_status(target_id):
    lock_freelancer()
    body = json_body({"status", "consent", "revision", "undoable"})
    if "revision" in body:
        require_revision(body["revision"])
    if "undoable" in body and type(body["undoable"]) is not bool:
        abort(400, "Ungültige Rückgängig-Option")
    target = assigned_target(target_id)
    save_lead_decision(target, body, undoable=body.get("undoable", False))
    database.session.commit()
    return jsonify(status=target.telephone_status, workflow=lead_workflow())
