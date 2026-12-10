from datetime import UTC, datetime

from flask import abort, g
from sqlalchemy import select

from app.build_creation import request_build
from app.database import database
from app.lead_assignment import maximum_open_leads, open_lead_count, open_lead_statuses
from app.lead_jobs import pause_lead_jobs
from app.mock_run_access import guard_mock_lead
from app.models import AuditLog, LeadDecision


def latest_decision():
    return database.session.scalar(select(LeadDecision).where(LeadDecision.freelancer_id == g.user.id).order_by(LeadDecision.id.desc()).limit(1))


def decision_revision(decision):
    return decision.id * 2 + int(decision.undone_at is not None) if decision else 0


def lead_workflow():
    latest = latest_decision()
    return {
        "revision": decision_revision(latest),
        "undo_target_id": latest.target_id if latest and latest.undoable and not latest.undone_at else None,
        "focus_target_id": latest.target_id if latest and latest.undone_at else None,
    }


def require_revision(revision):
    if type(revision) is not int or revision != decision_revision(latest_decision()):
        abort(409, "Die Kontakte wurden inzwischen geändert. Ansicht neu laden und die Auswahl prüfen.")


def lead_snapshot(target):
    return {
        "telephone_status": target.telephone_status,
        "email_approved": target.email_approved,
        "consent_at": target.consent_at.astimezone(UTC).isoformat() if target.consent_at else None,
    }


def synchronize_decision(target, before):
    if before["email_approved"]:
        pause_lead_jobs(target)
    if target.email_approved:
        request_build(target)


def save_lead_decision(target, body, *, undoable=False):
    guard_mock_lead(target)
    if "consent" in body and type(body["consent"]) is not bool:
        abort(400, "Ungültige Zustimmung")
    status = body.get("status")
    if not isinstance(status, str) or status not in {"NOT_CALLED", "EMAIL_APPROVED", "REJECTED", "UNREACHABLE", "NOT_SUITABLE", "DEFERRED"}:
        abort(400, "Ungültiger Status")
    if status in open_lead_statuses and target.telephone_status not in open_lead_statuses and open_lead_count() >= maximum_open_leads:
        abort(409, "Bereits 200 offene Kontakte zugewiesen; zuerst einen offenen Kontakt bearbeiten")
    before = lead_snapshot(target)
    if status == "EMAIL_APPROVED":
        if body.get("consent") is not True:
            abort(400, "Ausdrückliche Zustimmung zum E-Mail-Versand erforderlich")
        if not target.email_approved or not target.consent_at:
            target.consent_at = datetime.now(UTC)
        target.email_approved = True
    else:
        target.email_approved, target.consent_at = False, None
    target.telephone_status = status
    after = lead_snapshot(target)
    if before == after and status != "DEFERRED":
        return False
    synchronize_decision(target, before)
    database.session.add(
        LeadDecision(freelancer_id=g.user.id, target_id=target.id, before=before, after=after, undoable=undoable, created_at=datetime.now(UTC))
    )
    database.session.add(AuditLog(actor_id=g.user.id, action="LEAD_STATUS", entity=f"{target.id}:{status}"))
    database.session.flush()
    return True
