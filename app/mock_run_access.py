from flask import abort, g
from sqlalchemy import select, text

from app.database import database
from app.models import MockRun, MockRunSite, MockSite


def guard_mock_lead(target):
    site = database.session.scalar(select(MockSite.slug).where(MockSite.target_id == target.id))
    if site is None:
        return
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751020)"))
    case = database.session.scalar(select(MockRunSite).join(MockRun).where(MockRunSite.slug == site, MockRun.active_slot == 1))
    if case and g.get("mock_case_id") != case.id:
        abort(409, "Für diese Testkontakte läuft gerade der kontrollierte Gesamttest. Bitte warten Sie auf das Zurücksetzen.")
