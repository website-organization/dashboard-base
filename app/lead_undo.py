from datetime import UTC, datetime

from flask import abort, g
from sqlalchemy import select

from app.database import database
from app.lead_assignment import assigned_target, open_lead_count
from app.lead_changes import decision_revision, latest_decision, lead_snapshot, lead_workflow, synchronize_decision
from app.mock_run_access import guard_mock_lead
from app.models import AuditLog, Customer, LeadAssignment, Target


def release_replacement(decision):
    replacement = database.session.scalar(
        select(LeadAssignment)
        .join(Target)
        .where(
            LeadAssignment.freelancer_id == g.user.id,
            LeadAssignment.assigned_at >= decision.created_at,
            Target.telephone_status == "NOT_CALLED",
            Target.id != decision.target_id,
            ~select(Customer.id).where(Customer.target_id == Target.id).exists(),
        )
        .order_by(LeadAssignment.assigned_at.desc(), LeadAssignment.id.desc())
        .with_for_update(of=[LeadAssignment, Target])
        .limit(1)
    )
    if replacement is None:
        abort(409, "Zehn offene Kontakte vorhanden; Rückgängig kann keinen neu zugeteilten Kontakt freigeben")
    database.session.delete(replacement)
    database.session.flush()


def undo_lead_decision(revision):
    decision = latest_decision()
    if decision and decision.undone_at and type(revision) is int and revision == decision.id * 2:
        return lead_workflow()
    if decision is None or type(revision) is not int or revision != decision_revision(decision) or not decision.undoable or decision.undone_at:
        abort(409, "Keine aktuelle mobile Entscheidung zum Rückgängigmachen vorhanden")
    target = assigned_target(decision.target_id)
    guard_mock_lead(target)
    if lead_snapshot(target) != decision.after:
        abort(409, "Der Kontakt wurde inzwischen geändert; die alte Entscheidung kann nicht überschrieben werden")
    if decision.before["telephone_status"] == "NOT_CALLED" and target.telephone_status != "NOT_CALLED" and open_lead_count() >= 10:
        release_replacement(decision)
    for key, value in decision.before.items():
        setattr(target, key, datetime.fromisoformat(value) if key == "consent_at" and value else value)
    synchronize_decision(target, decision.after)
    decision.undone_at = datetime.now(UTC)
    database.session.add(AuditLog(actor_id=g.user.id, action="LEAD_UNDO", entity=f"{target.id}:{decision.id}"))
    database.session.flush()
    return lead_workflow()
