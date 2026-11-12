import re
from datetime import UTC, datetime

from flask import abort
from sqlalchemy import select

from app.database import database
from app.e2e_scenarios import scenario_unavailable, scenarios
from app.models import AuditLog, Job
from app.queue import enqueue
from app.test_start_guard import lock_test_start


def begin_sequence(body, actor_id):
    if not isinstance(body, dict) or set(body) != {"request_key", "test_ids", "confirmed"}:
        abort(400, "Bestätigte eindeutige E2E-Auswahl erforderlich")
    key, selected = body["request_key"], body["test_ids"]
    if body["confirmed"] is not True or not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
        abort(400, "Bestätigte eindeutige E2E-Auswahl erforderlich")
    if (
        not isinstance(selected, list)
        or not selected
        or len(selected) > len(scenarios)
        or any(not isinstance(value, str) or value not in scenarios for value in selected)
        or len(selected) != len(set(selected))
    ):
        abort(400, "Mindestens einen vorhandenen E2E-Test ohne doppelte Kennung auswählen")
    lock_test_start()
    existing = database.session.scalar(select(Job).where(Job.deduplication_key == "e2e-sequence:" + key))
    if existing:
        if existing.kind != "E2E_SEQUENCE" or existing.payload.get("test_ids") != selected or existing.payload.get("requested_by") != actor_id:
            abort(409, "Der Auswahlauftrag gehört zu einer anderen Auswahl oder Person")
        return existing
    for identifier in selected:
        reason = scenario_unavailable(identifier)
        if reason:
            abort(503, reason)
    payload = {
        "version": 1,
        "request_key": key,
        "test_ids": selected,
        "requested_by": actor_id,
        "requested_at": datetime.now(UTC).isoformat(),
        "status": "QUEUED",
        "results": [],
    }
    identifier = enqueue("E2E_SEQUENCE", "e2e-sequence:" + key, payload)
    database.session.add(AuditLog(actor_id=actor_id, action="E2E_SEQUENCE_REQUESTED", entity="e2e-sequence:" + str(identifier)))
    database.session.commit()
    return database.session.get(Job, identifier)


def cancel_sequence(identifier, actor_id):
    if type(identifier) is not int or not 1 <= identifier <= 2147483647:
        abort(404)
    lock_test_start()
    job = database.session.scalar(select(Job).where(Job.id == identifier, Job.kind == "E2E_SEQUENCE").with_for_update())
    if job is None:
        abort(404)
    if job.status in {"PENDING", "RUNNING"} and not job.payload.get("completed_at"):
        if not job.payload.get("cancel_requested"):
            job.payload = {**job.payload, "cancel_requested": True}
            database.session.add(AuditLog(actor_id=actor_id, action="E2E_SEQUENCE_CANCELLED", entity="e2e-sequence:" + str(job.id)))
        database.session.commit()
    return job
