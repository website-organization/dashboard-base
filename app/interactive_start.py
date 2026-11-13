import re
import secrets

from flask import abort
from sqlalchemy import select, text

from app.database import database
from app.interactive_definition import interactive_control, interactive_slug
from app.interactive_setup import ensure_interactive_setup
from app.models import AuditLog, Customer, MockRun, MockRunSite, Target, User
from app.queue import enqueue
from app.test_start_guard import lock_test_start, require_idle_test_runtime


def begin_interactive_run(actor_id, body):
    key, mode = body.get("request_key"), body.get("mode")
    if body.get("confirmed") is not True or not isinstance(mode, str) or mode not in {"INTERACTIVE", "AUTOMATIC"}:
        abort(400, "Interaktiven oder vollautomatischen Test ausdrücklich starten.")
    if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
        abort(400, "Eindeutiger Testauftrag erforderlich.")
    actor = database.session.get(User, actor_id)
    if not actor or actor.role != "ADMIN":
        abort(403)
    lock_test_start()
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751020)"))
    existing = database.session.scalar(select(MockRun).where(MockRun.request_key == key))
    if existing:
        control = interactive_control(existing.report)
        if not control or existing.requested_by != actor_id or control["mode"] != mode:
            abort(409, "Dieser Testauftrag gehört zu einem anderen Ablauf.")
        database.session.rollback()
        return existing
    require_idle_test_runtime()
    site = ensure_interactive_setup(actor_id)
    target = database.session.get(Target, site.target_id)
    if target.telephone_status != "NOT_CALLED" or target.email_approved or target.consent_at:
        abort(409, "Der interaktive Testlead muss zuerst bereinigt werden.")
    if database.session.scalar(select(Customer.id).where(Customer.target_id == target.id)):
        abort(409, "Der interaktive Testkunde muss zuerst bereinigt werden.")
    control = {
        "mode": mode,
        "status": "RUNNING",
        "revision": 0,
        "continue_revision": None,
        "branch_index": 0,
        "branches": [],
        "admin_changes": 0,
        "updates": 0,
        "events": [],
    }
    run = MockRun(id=secrets.token_hex(16), requested_by=actor_id, request_key=key, report={"interactive": control})
    database.session.add(run)
    database.session.flush()
    database.session.add(MockRunSite(run_id=run.id, slug=interactive_slug, report={}))
    database.session.add(AuditLog(actor_id=actor_id, action="INTERACTIVE_TEST_REQUESTED", entity="mock-run:" + run.id))
    enqueue("MOCK_RUN", "mock-run:" + run.id, {"run_id": run.id})
    database.session.commit()
    return run
