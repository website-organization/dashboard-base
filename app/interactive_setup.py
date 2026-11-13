from flask import abort
from sqlalchemy import select

from app.database import database
from app.interactive_definition import interactive_definition, interactive_slug, interactive_username
from app.mock_catalog import mock_original_url
from app.mock_freelancer import new_mock_freelancer
from app.models import AuditLog, Customer, LeadAssignment, MockSite, Target, User


def verify_interactive_setup(require_freelancer=True):
    site = database.session.get(MockSite, interactive_slug)
    user = database.session.get(User, site.freelancer_id) if site and site.freelancer_id is not None else None
    target = database.session.get(Target, site.target_id) if site else None
    if not site or not target:
        abort(409, "Die getrennte interaktive Testgrundlage fehlt oder wurde verändert.")
    if site.freelancer_id is None and not require_freelancer:
        if database.session.scalar(select(LeadAssignment.id).where(LeadAssignment.target_id == target.id)):
            abort(409, "Der zurückgesetzte interaktive Testlead besitzt eine fremde Zuweisung.")
        if database.session.scalar(select(Customer.id).where(Customer.target_id == target.id)):
            abort(409, "Der interaktive Testkunde ist noch nicht bereinigt.")
        if target.telephone_status != "NOT_CALLED" or target.email_approved or target.consent_at:
            abort(409, "Der interaktive Testlead ist noch nicht vollständig zurückgesetzt.")
    elif not user or user.username != interactive_username or user.role != "FREELANCER":
        abort(409, "Der zugeordnete interaktive Mock-Freelancer fehlt oder wurde verändert.")
    else:
        assigned = list(database.session.scalars(select(LeadAssignment.target_id).where(LeadAssignment.freelancer_id == user.id)))
        if assigned != [target.id]:
            abort(409, "Der interaktive Mock-Freelancer darf ausschließlich seinen eigenen Testlead besitzen.")
    if target.url != mock_original_url(interactive_slug):
        abort(409, "Der interaktive Mock-Freelancer darf ausschließlich seinen eigenen Testlead besitzen.")
    if any(getattr(target, key) != interactive_definition[key] for key in ("contact_person", "email", "phone_number")):
        abort(409, "Die feste Identität des interaktiven Testleads wurde verändert.")
    return site


def ensure_interactive_setup(actor_id):
    site = database.session.get(MockSite, interactive_slug)
    if site:
        verify_interactive_setup(require_freelancer=False)
        if site.freelancer_id is None:
            user = new_mock_freelancer(interactive_username)
            site.freelancer_id = user.id
            database.session.add(LeadAssignment(target_id=site.target_id, freelancer_id=user.id))
            database.session.add(AuditLog(actor_id=actor_id, action="RESTORE_INTERACTIVE_FREELANCER", entity=interactive_slug))
            database.session.flush()
        return verify_interactive_setup()
    if database.session.scalar(select(Target.id).where(Target.url == mock_original_url(interactive_slug))):
        abort(409, "Die interaktive Originaladresse besitzt bereits eine fremde Zuordnung.")
    user = new_mock_freelancer(interactive_username)
    target = Target(
        url=mock_original_url(interactive_slug),
        **{key: interactive_definition[key] for key in ("contact_person", "email", "phone_number")},
    )
    database.session.add(target)
    database.session.flush()
    site = MockSite(slug=interactive_slug, target_id=target.id, freelancer_id=user.id)
    database.session.add_all([site, LeadAssignment(target_id=target.id, freelancer_id=user.id)])
    database.session.add(AuditLog(actor_id=actor_id, action="SETUP_INTERACTIVE_TEST", entity=interactive_slug))
    database.session.flush()
    return verify_interactive_setup()
