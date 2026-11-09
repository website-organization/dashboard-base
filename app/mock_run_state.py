import re
import secrets
from datetime import UTC, datetime

from flask import abort
from sqlalchemy import select, text

from app.build_progress import check_job_lease
from app.database import database
from app.mock_setup import verify_mock_setup
from app.models import AuditLog, Customer, MockRun, MockRunSite, MockSite, Target, User
from app.queue import enqueue


def begin_mock_run(actor_id, request_key):
    if not isinstance(request_key, str) or not re.fullmatch(r"[a-f0-9]{32}", request_key):
        abort(400, "Eindeutiger Testauftrag erforderlich.")
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751020)"))
    actor = database.session.get(User, actor_id)
    if not actor or actor.role != "ADMIN":
        abort(403)
    existing = database.session.scalar(select(MockRun).where(MockRun.request_key == request_key))
    if existing:
        database.session.rollback()
        return existing
    if database.session.scalar(select(MockRun.id).where(MockRun.active_slot == 1)):
        abort(409, "Ein Gesamttest läuft bereits oder wird noch zurückgesetzt.")
    sites = list(database.session.scalars(select(MockSite).order_by(MockSite.slug)))
    verify_mock_setup(sites)
    for site in sites:
        customer = database.session.scalar(select(Customer.id).where(Customer.target_id == site.target_id))
        target = database.session.get(Target, site.target_id)
        if customer or target.telephone_status != "NOT_CALLED" or target.email_approved or target.consent_at:
            abort(409, "Die Mock-Kontakte müssen vor dem Start vollständig zurückgesetzt sein.")
    run = MockRun(id=secrets.token_hex(16), requested_by=actor.id, request_key=request_key)
    database.session.add(run)
    database.session.flush()
    for site in sites:
        database.session.add(MockRunSite(run_id=run.id, slug=site.slug))
    database.session.add(AuditLog(actor_id=actor.id, action="MOCK_RUN_REQUESTED", entity="mock-run:" + run.id))
    enqueue("MOCK_RUN", "mock-run:" + run.id, {"run_id": run.id})
    database.session.commit()
    return run


def owned_run_site(identifier, locked=False):
    if type(identifier) is not int or identifier < 1:
        raise ValueError("Eindeutige Mock-Testwebsite erforderlich")
    query = select(MockRunSite).where(MockRunSite.id == identifier)
    case = database.session.scalar(query)
    if case is None:
        raise ValueError("Zugeordnete Mock-Testwebsite fehlt")
    run_query = select(MockRun).where(MockRun.id == case.run_id)
    run = database.session.scalar(run_query.with_for_update().execution_options(populate_existing=True) if locked else run_query)
    if locked:
        case = database.session.scalar(query.with_for_update().execution_options(populate_existing=True))
    if not run or case.run_id != run.id or run.active_slot != 1 or run.status not in {"QUEUED", "RUNNING", "RESETTING"}:
        raise ValueError("Aktiver zugeordneter Mock-Gesamttest fehlt")
    sites = list(database.session.scalars(select(MockSite).order_by(MockSite.slug)))
    verify_mock_setup(sites)
    site = database.session.get(MockSite, case.slug)
    customer = database.session.get(Customer, case.customer_id) if case.customer_id else None
    if not site or case.customer_id and (not customer or customer.target_id != site.target_id or customer.slug != site.slug):
        raise ValueError("Kunde gehört nicht zur festen Mock-Testwebsite")
    return case, run, site, customer


def save_mock_step(case, stage, **proof):
    check_job_lease()
    expected_run = case.run_id
    owned, run, _, _ = owned_run_site(case.id, locked=True)
    if owned.run_id != expected_run or run.status == "RESETTING":
        raise ValueError("Mock-Testlauf wurde geändert")
    owned.stage = stage
    owned.report = {**owned.report, **proof}
    run.status, run.updated_at = "RUNNING", datetime.now(UTC)
    run.stage = stage
    check_job_lease(lock=True)
    database.session.commit()
