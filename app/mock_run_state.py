import re
import secrets
from datetime import UTC, datetime

from flask import abort
from sqlalchemy import select, text

from app.build_progress import check_job_lease
from app.database import database
from app.e2e_readiness import website_runtime_unavailable
from app.interactive_definition import interactive_control
from app.interactive_setup import verify_interactive_setup
from app.interactive_state import interactive_transition
from app.mock_catalog import mock_definitions
from app.mock_setup import prepare_mock_sites, verify_mock_setup
from app.mock_step_evidence import finish_step, queue_step
from app.mock_step_plan import next_case_step, website_scenario
from app.mock_step_values import measured_report
from app.models import AuditLog, Customer, MockRun, MockRunSite, MockSite, Target, User
from app.queue import enqueue
from app.test_start_guard import lock_test_start, require_idle_test_runtime


def begin_mock_run(actor_id, request_key, sequence_id=None, scenario="website-flow"):
    if not isinstance(request_key, str) or not re.fullmatch(r"[a-f0-9]{32}", request_key):
        abort(400, "Eindeutiger Testauftrag erforderlich.")
    try:
        website_scenario({"scenario": scenario})
    except ValueError:
        abort(400, "Bekannter Website-Testablauf erforderlich.")
    lock_test_start()
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751020)"))
    actor = database.session.get(User, actor_id)
    if not actor or actor.role != "ADMIN":
        abort(403)
    existing = database.session.scalar(select(MockRun).where(MockRun.request_key == request_key))
    if existing:
        try:
            same = not interactive_control(existing.report) and existing.requested_by == actor.id and website_scenario(existing.report) == scenario
        except ValueError:
            same = False
        database.session.rollback()
        if not same:
            abort(409, "Testauftrag gehört zu einem anderen Admin oder Ablauf.")
        return existing
    require_idle_test_runtime(sequence_id)
    sites = prepare_mock_sites(actor.id)
    verify_mock_setup(sites)
    reason = website_runtime_unavailable()
    if reason:
        abort(503, reason)
    for site in sites:
        customer = database.session.scalar(select(Customer.id).where(Customer.target_id == site.target_id))
        target = database.session.get(Target, site.target_id)
        if customer or target.telephone_status != "NOT_CALLED" or target.email_approved or target.consent_at:
            abort(409, "Die Mock-Kontakte müssen vor dem Start vollständig zurückgesetzt sein.")
    run = MockRun(
        id=secrets.token_hex(16),
        requested_by=actor.id,
        request_key=request_key,
        report={"scenario": scenario, "step_evidence_version": 1, "video_evidence_version": 1, "cleanup_step": []},
    )
    database.session.add(run)
    database.session.flush()
    for site in sites:
        database.session.add(
            MockRunSite(run_id=run.id, slug=site.slug, report={"scenario": scenario, "step_evidence_version": 1, "step_evidence": []})
        )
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
    if website_scenario(case.report) != website_scenario(run.report):
        raise ValueError("Testwebsite gehört zu einem anderen gewählten Ablauf")
    if interactive_control(run.report):
        interactive_site = verify_interactive_setup()
        if case.slug != interactive_site.slug:
            raise ValueError("Interaktiver Testlauf darf nur seine eigene dritte Mockwebsite verwenden")
    else:
        sites = list(database.session.scalars(select(MockSite).where(MockSite.slug.in_(mock_definitions)).order_by(MockSite.slug)))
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
    if {"scenario", "step_evidence_version", "step_evidence"} & proof.keys():
        raise ValueError("Eigene Ablauf- und Zeitnachweise dürfen nicht durch Geschäftsdaten ersetzt werden")
    if interactive_control(run.report):
        interactive_transition(owned, stage, **proof)
        return
    stage = next_case_step(owned.slug, owned.stage, stage, website_scenario(run.report))
    if stage == "COMPLETE":
        proof = {**proof, "complete": True}
    report = {**owned.report, **proof}
    now = datetime.now(UTC)
    if measured_report(report):
        entries = finish_step(report.get("step_evidence", []), owned.stage, "PASSED", now)
        report["step_evidence"] = queue_step(entries, stage, now) if stage != "COMPLETE" else entries
    owned.stage, owned.report = stage, report
    run.status, run.updated_at = "RUNNING", now
    run.stage = stage
    check_job_lease(lock=True)
    database.session.commit()
