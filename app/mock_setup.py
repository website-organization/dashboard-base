import secrets

from flask import abort
from sqlalchemy import select, text

from app.database import database
from app.mock_catalog import mock_definitions, mock_live_hostname, mock_original_url
from app.models import AuditLog, LeadAssignment, MockSite, Target, User
from app.security import encrypt_password


def mock_catalog():
    records = database.session.execute(select(MockSite, User).join(User).order_by(MockSite.slug)).all()
    return {
        "configured": len(records) == len(mock_definitions),
        "sites": [
            {
                "slug": site.slug,
                "name": mock_definitions[site.slug]["name"],
                "original_url": mock_original_url(site.slug),
                "live_hostname": mock_live_hostname(site.slug),
                "target_id": site.target_id,
                "freelancer_id": user.id,
                "freelancer_username": user.username,
            }
            for site, user in records
        ],
    }


def verify_mock_setup(records):
    if {value.slug for value in records} != set(mock_definitions) or len({value.freelancer_id for value in records}) != 1:
        abort(409, "Die Mock-Zuordnung ist unvollständig oder wurde verändert.")
    identifiers = {value.target_id for value in records}
    user = database.session.get(User, records[0].freelancer_id)
    if not user or user.username != "mock-websites-freelancer" or user.role != "FREELANCER":
        abort(409, "Der zugeordnete Mock-Freelancer fehlt oder wurde verändert.")
    assigned = set(database.session.scalars(select(LeadAssignment.target_id).where(LeadAssignment.freelancer_id == user.id)))
    if assigned != identifiers:
        abort(409, "Der Mock-Freelancer muss ausschließlich die zwei Mock-Targets besitzen.")
    for record in records:
        target = database.session.get(Target, record.target_id)
        definition = mock_definitions[record.slug]
        if (
            not target
            or target.url != mock_original_url(record.slug)
            or any(getattr(target, key) != definition[key] for key in ("contact_person", "email", "phone_number"))
        ):
            abort(409, "Ein Mock-Target stimmt nicht mehr mit seiner festen Zuordnung überein.")


def ensure_mock_sites(actor_id):
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751020)"))
    actor = database.session.get(User, actor_id)
    if not actor or actor.role != "ADMIN":
        abort(403)
    records = list(database.session.scalars(select(MockSite).order_by(MockSite.slug)))
    if records:
        verify_mock_setup(records)
        database.session.rollback()
        return mock_catalog()
    username = "mock-websites-freelancer"
    if database.session.scalar(select(User.id).where(User.username == username)):
        abort(409, "Der vorgesehene Nutzername ist bereits belegt; fremde Nutzer werden nicht übernommen.")
    if database.session.scalar(select(Target.id).where(Target.url.in_([mock_original_url(slug) for slug in mock_definitions]))):
        abort(409, "Eine Mock-Originaladresse existiert bereits ohne gesicherte Mock-Zuordnung.")
    ciphertext, nonce, tag = encrypt_password(username, secrets.token_urlsafe(8)[:10])
    user = User(username=username, role="FREELANCER", password_ciphertext=ciphertext, password_nonce=nonce, password_tag=tag)
    database.session.add(user)
    database.session.flush()
    for slug, definition in mock_definitions.items():
        target = Target(url=mock_original_url(slug), **{key: definition[key] for key in ("contact_person", "email", "phone_number")})
        database.session.add(target)
        database.session.flush()
        database.session.add(LeadAssignment(target_id=target.id, freelancer_id=user.id))
        database.session.add(MockSite(slug=slug, target_id=target.id, freelancer_id=user.id))
    database.session.add(AuditLog(actor_id=actor_id, action="SETUP_MOCK_WEBSITES", entity="mock-websites:two-fixtures"))
    database.session.commit()
    return mock_catalog()
