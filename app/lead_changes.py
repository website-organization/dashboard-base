from datetime import UTC, datetime

from flask import abort, g
from sqlalchemy import select

from app.build_creation import request_build
from app.database import database
from app.lead_assignment import open_lead_count
from app.lead_jobs import pause_lead_jobs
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
        "media_consent": target.media_consent,
    }


def synchronize_decision(target, before):
    if before["email_approved"]:
        pause_lead_jobs(target)
    if target.email_approved:
        request_build(target)


def save_lead_decision(target, body, *, undoable=False):
    if "consent" in body and type(body["consent"]) is not bool:
        abort(400, "Ungültige Zustimmung")
    if "media_consent" in body and (not isinstance(body["media_consent"], str) or len(body["media_consent"]) > 4000):
        abort(400, "Ungültiger Medienumfang")
    status = body.get("status")
    if not isinstance(status, str) or status not in {"NOT_CALLED", "EMAIL_APPROVED", "REJECTED", "UNREACHABLE", "NOT_SUITABLE"}:
        abort(400, "Ungültiger Status")
    if status == "NOT_CALLED" and target.telephone_status != "NOT_CALLED" and open_lead_count() >= 10:
        abort(409, "Bereits zehn offene Kontakte zugewiesen; zuerst einen offenen Kontakt bearbeiten")
    before = lead_snapshot(target)
    if status == "EMAIL_APPROVED":
        media = body.get("media_consent")
        if body.get("consent") is not True or not isinstance(media, str) or not media.strip() or len(media) > 4000:
            abort(400, "Zustimmung und Medienumfang erforderlich")
        if not target.email_approved:
            target.consent_at = datetime.now(UTC)
        target.email_approved, target.media_consent = True, media
    else:
        target.email_approved, target.consent_at, target.media_consent = False, None, None
    target.telephone_status = status
    after = lead_snapshot(target)
    if before == after:
        return False
    synchronize_decision(target, before)
    database.session.add(
        LeadDecision(freelancer_id=g.user.id, target_id=target.id, before=before, after=after, undoable=undoable, created_at=datetime.now(UTC))
    )
    database.session.add(AuditLog(actor_id=g.user.id, action="LEAD_STATUS", entity=f"{target.id}:{status}"))
    database.session.flush()
    return True
