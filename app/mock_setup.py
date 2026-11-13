from flask import abort
from sqlalchemy import select, text

from app.database import database
from app.mock_catalog import mock_definitions, mock_live_hostname, mock_original_url
from app.mock_freelancer import new_mock_freelancer
from app.models import AuditLog, Customer, LeadAssignment, MockSite, Target, User


def mock_catalog():
    records = database.session.execute(
        select(MockSite, User).outerjoin(User).where(MockSite.slug.in_(mock_definitions)).order_by(MockSite.slug)
    ).all()
    return {
        "configured": len(records) == len(mock_definitions) and all(user for _, user in records),
        "sites": [
            {
                "slug": site.slug,
                "name": mock_definitions[site.slug]["name"],
                "original_url": mock_original_url(site.slug),
                "live_hostname": mock_live_hostname(site.slug),
                "target_id": site.target_id,
                "freelancer_id": user.id if user else None,
                "freelancer_username": user.username if user else None,
            }
            for site, user in records
        ],
    }


def verify_mock_setup(records, require_freelancer=True):
    if {value.slug for value in records} != set(mock_definitions) or len({value.freelancer_id for value in records}) != 1:
        abort(409, "Die Mock-Zuordnung ist unvollständig oder wurde verändert.")
    identifiers = {value.target_id for value in records}
    identifier = records[0].freelancer_id
    if identifier is None:
        if require_freelancer:
            abort(409, "Der Testzugang muss vor der Bearbeitung eingerichtet werden.")
        if database.session.scalar(select(LeadAssignment.id).where(LeadAssignment.target_id.in_(identifiers))):
            abort(409, "Die zurückgesetzten Mock-Leads besitzen eine fremde Zuweisung.")
        if database.session.scalar(select(Customer.id).where(Customer.target_id.in_(identifiers))):
            abort(409, "Ein Mock-Kunde ist noch nicht bereinigt.")
    else:
        user = database.session.get(User, identifier)
        if not user or user.username != "mock-websites-freelancer" or user.role != "FREELANCER":
            abort(409, "Der zugeordnete Mock-Freelancer fehlt oder wurde verändert.")
        assigned = set(database.session.scalars(select(LeadAssignment.target_id).where(LeadAssignment.freelancer_id == user.id)))
        if assigned != identifiers:
            abort(409, "Der Mock-Freelancer muss ausschließlich die zwei Mock-Leads besitzen.")
    for record in records:
        target = database.session.get(Target, record.target_id)
        definition = mock_definitions[record.slug]
        if (
            not target
            or target.url != mock_original_url(record.slug)
            or any(getattr(target, key) != definition[key] for key in ("contact_person", "email", "phone_number"))
        ):
            abort(409, "Ein Mock-Lead stimmt nicht mehr mit seiner festen Zuordnung überein.")
        if identifier is None and (target.telephone_status != "NOT_CALLED" or target.email_approved or target.consent_at):
            abort(409, "Der Mock-Lead ist noch nicht vollständig zurückgesetzt.")


def prepare_mock_sites(actor_id):
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751020)"))
    actor = database.session.get(User, actor_id)
    if not actor or actor.role != "ADMIN":
        abort(403)
    records = list(database.session.scalars(select(MockSite).where(MockSite.slug.in_(mock_definitions)).order_by(MockSite.slug)))
    if records:
        verify_mock_setup(records, require_freelancer=False)
        if records[0].freelancer_id is not None:
            return records
        user = new_mock_freelancer("mock-websites-freelancer")
        for site in records:
            site.freelancer_id = user.id
            database.session.add(LeadAssignment(target_id=site.target_id, freelancer_id=user.id))
        database.session.add(AuditLog(actor_id=actor_id, action="RESTORE_MOCK_FREELANCER", entity="mock-websites:two-fixtures"))
        database.session.flush()
        verify_mock_setup(records)
        return records
    username = "mock-websites-freelancer"
    if database.session.scalar(select(Target.id).where(Target.url.in_([mock_original_url(slug) for slug in mock_definitions]))):
        abort(409, "Eine Mock-Originaladresse existiert bereits ohne gesicherte Mock-Zuordnung.")
    user = new_mock_freelancer(username)
    for slug, definition in mock_definitions.items():
        target = Target(url=mock_original_url(slug), **{key: definition[key] for key in ("contact_person", "email", "phone_number")})
        database.session.add(target)
        database.session.flush()
        database.session.add(LeadAssignment(target_id=target.id, freelancer_id=user.id))
        database.session.add(MockSite(slug=slug, target_id=target.id, freelancer_id=user.id))
    database.session.add(AuditLog(actor_id=actor_id, action="SETUP_MOCK_WEBSITES", entity="mock-websites:two-fixtures"))
    database.session.flush()
    return list(database.session.scalars(select(MockSite).where(MockSite.slug.in_(mock_definitions)).order_by(MockSite.slug)))


def ensure_mock_sites(actor_id):
    prepare_mock_sites(actor_id)
    database.session.commit()
    return mock_catalog()
