import secrets

from flask import abort
from sqlalchemy import delete, select, update

from app.database import database
from app.interactive_definition import interactive_slug, interactive_username
from app.mock_catalog import mock_definitions
from app.models import (
    AdminPreviewSettings,
    AuditLog,
    Customer,
    LeadAssignment,
    LeadDecision,
    MockRun,
    MockRunSite,
    MockSite,
    PaymentReview,
    Target,
    User,
)
from app.security import encrypt_password


def new_mock_freelancer(username):
    if username not in {"mock-websites-freelancer", interactive_username}:
        raise ValueError("Fest zugeordneter Mock-Nutzername erforderlich")
    if database.session.scalar(select(User.id).where(User.username == username)):
        abort(409, "Der vorgesehene Mock-Nutzername ist bereits belegt; fremde Nutzer werden nicht übernommen.")
    ciphertext, nonce, tag = encrypt_password(username, secrets.token_urlsafe(8)[:10])
    user = User(username=username, role="FREELANCER", password_ciphertext=ciphertext, password_nonce=nonce, password_tag=tag)
    database.session.add(user)
    database.session.flush()
    return user


def remove_mock_freelancer(records, actor_id, run_id=None):
    slugs = {site.slug for site in records}
    username = "mock-websites-freelancer" if slugs == set(mock_definitions) else interactive_username if slugs == {interactive_slug} else None
    if username is None or len(records) != len(slugs):
        raise ValueError("Nur eine vollständige feste Mock-Zuordnung darf bereinigt werden")
    if run_id is not None:
        run = database.session.get(MockRun, run_id)
        cases = list(database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run_id)))
        if (
            not run
            or run.status != "RESETTING"
            or run.active_slot != 1
            or {case.slug for case in cases} != slugs
            or len(cases) != len(slugs)
            or any(case.stage != "RESET_COMPLETE" or case.customer_id or case.invoice_id or case.transaction_id for case in cases)
        ):
            raise ValueError("Mock-Freelancer darf erst nach vollständiger Bereinigung seines eigenen Testlaufs entfernt werden")
    else:
        active = select(MockRun.id).join(MockRunSite).where(MockRun.active_slot == 1, MockRunSite.slug.in_(slugs))
        if database.session.scalar(active.limit(1)):
            raise ValueError("Ein aktiver Mock-Testlauf benötigt seinen Freelancer weiterhin")
    identifiers = {site.freelancer_id for site in records}
    if identifiers == {None}:
        return None
    if len(identifiers) != 1 or None in identifiers:
        raise ValueError("Mock-Freelancer besitzt keine eindeutige eigene Zuordnung")
    identifier = next(iter(identifiers))
    user = database.session.scalar(select(User).where(User.id == identifier).with_for_update())
    if not user or user.role != "FREELANCER" or user.username != username:
        raise ValueError("Fremder Nutzer darf nicht als Mock-Freelancer entfernt werden")
    linked = set(database.session.scalars(select(MockSite.slug).where(MockSite.freelancer_id == identifier)))
    if linked != slugs:
        raise ValueError("Mock-Freelancer ist zusätzlich anderen Testgrundlagen zugeordnet")
    targets = {site.target_id for site in records}
    assigned = set(database.session.scalars(select(LeadAssignment.target_id).where(LeadAssignment.freelancer_id == identifier)))
    if assigned != targets or database.session.scalar(select(Customer.id).where(Customer.target_id.in_(targets))):
        raise ValueError("Mock-Kunden und ausschließlich eigene Zuweisungen müssen zuerst vollständig bereinigt sein")
    for target in database.session.scalars(select(Target).where(Target.id.in_(targets))):
        if target.telephone_status != "NOT_CALLED" or target.email_approved or target.consent_at:
            raise ValueError("Mock-Lead muss vor dem Entfernen seines Freelancers zurückgesetzt sein")
    if database.session.scalar(select(LeadDecision.id).where(LeadDecision.freelancer_id == identifier, LeadDecision.target_id.not_in(targets))):
        raise ValueError("Mock-Freelancer besitzt fremde Leadentscheidungen")
    for model, column in [
        (AdminPreviewSettings, AdminPreviewSettings.actor_id),
        (PaymentReview, PaymentReview.actor_id),
        (MockRun, MockRun.requested_by),
    ]:
        if database.session.scalar(select(model).where(column == identifier).limit(1)):
            raise ValueError("Mock-Freelancer wird von einem fremden Geschäftsvorgang referenziert")
    logs = list(database.session.scalars(select(AuditLog).where(AuditLog.actor_id == identifier)))
    for entry in logs:
        if entry.action not in {"LEAD_STATUS", "LEAD_UNDO"} or entry.entity.split(":", 1)[0] not in {str(value) for value in targets}:
            raise ValueError("Mock-Freelancer besitzt nicht zugeordnete Prüfprotokolle")
    database.session.execute(delete(LeadDecision).where(LeadDecision.freelancer_id == identifier, LeadDecision.target_id.in_(targets)))
    database.session.execute(delete(LeadAssignment).where(LeadAssignment.freelancer_id == identifier, LeadAssignment.target_id.in_(targets)))
    database.session.execute(update(AuditLog).where(AuditLog.actor_id == identifier).values(actor_id=None))
    for site in records:
        site.freelancer_id = None
    database.session.flush()
    database.session.delete(user)
    database.session.add(AuditLog(actor_id=actor_id, action="MOCK_FREELANCER_REMOVED", entity=f"mock-freelancer:{identifier}:{username}"))
    database.session.flush()
    return identifier
