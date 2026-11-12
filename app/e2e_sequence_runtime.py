import re
from datetime import UTC, datetime

from flask import g
from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.admin_test_runs import begin_test_run
from app.build_progress import check_job_lease
from app.database import database
from app.e2e_scenarios import scenario_unavailable, scenarios
from app.e2e_sequence_children import (
    cancel_sequence_child,
    owned_sequence_child,
    recover_sequence_lead,
    sequence_child_key,
    sequence_child_outcome,
    sequence_child_reference,
    sequence_result,
)
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.mock_run_state import begin_mock_run
from app.models import Job, JobLog, User
from app.test_start_guard import lock_test_start


def current_sequence():
    lock_test_start()
    check_job_lease(lock=True)
    job = database.session.get(Job, g.job_envelope["id"])
    payload = job.payload
    selected, results = payload.get("test_ids"), payload.get("results")
    if (
        job.kind != "E2E_SEQUENCE"
        or type(payload.get("version")) is not int
        or payload["version"] != 1
        or not isinstance(selected, list)
        or not selected
        or any(not isinstance(value, str) or value not in scenarios for value in selected)
        or len(set(selected)) != len(selected)
        or not isinstance(payload.get("request_key"), str)
        or not re.fullmatch(r"[a-f0-9]{32}", payload["request_key"])
        or type(payload.get("requested_by")) is not int
        or not isinstance(results, list)
        or len(results) > len(selected)
    ):
        raise JobActionRequired("E2E_SELECTION_INVALID")
    for index, result in enumerate(results):
        if (
            not isinstance(result, dict)
            or result.get("scenario") != selected[index]
            or result.get("status") not in ("PASSED", "FAILED", "CANCELLED", "SKIPPED")
        ):
            raise JobActionRequired("E2E_SELECTION_RESULT_INVALID")
        if result["status"] == "SKIPPED":
            if not payload.get("cancel_requested") or result.get("run_id") is not None:
                raise JobActionRequired("E2E_SELECTION_RESULT_INVALID")
        else:
            child = owned_sequence_child(job, selected[index])
            if (
                child is None
                or result.get("run_id") != sequence_child_reference(selected[index], child)
                or result["status"] != sequence_child_outcome(selected[index], child)
            ):
                raise JobActionRequired("E2E_SELECTION_RESULT_UNCONFIRMED")
    return job


def save_sequence(job, **values):
    check_job_lease(lock=True)
    job.payload = {**job.payload, **values}
    database.session.add(JobLog(job_id=job.id, event="E2E_SEQUENCE:" + job.payload["status"]))
    database.session.commit()


def defer_sequence(job, status, reason, detail=None):
    save_sequence(job, status=status, wait_reason=detail or reason)
    raise JobDeferred(reason, 3)


def advance_sequence(_payload):
    job = current_sequence()
    if job.payload.get("completed_at"):
        return
    selected, results = job.payload["test_ids"], list(job.payload["results"])
    if len(results) == len(selected):
        status = "CANCELLED" if job.payload.get("cancel_requested") else "PASSED" if all(row["status"] == "PASSED" for row in results) else "FAILED"
        save_sequence(job, status=status, completed_at=datetime.now(UTC).isoformat(), current_run_id=None, wait_reason=None)
        return
    scenario = selected[len(results)]
    child = owned_sequence_child(job, scenario)
    if child is not None:
        reference = sequence_child_reference(scenario, child)
        if job.payload.get("current_run_id") not in {None, reference}:
            raise JobActionRequired("E2E_CHILD_REFERENCE_CHANGED")
        if job.payload.get("current_run_id") is None:
            save_sequence(job, current_run_id=reference, status="RUNNING")
        outcome = sequence_child_outcome(scenario, child)
        if outcome:
            results.append(sequence_result(scenario, child, outcome))
            save_sequence(job, results=results, current_run_id=None, status="RUNNING", wait_reason=None)
            raise JobDeferred("E2E_CHILD_PENDING", 1)
        if job.payload.get("cancel_requested"):
            cancel_sequence_child(job, scenario, child)
        recovering = recover_sequence_lead(job, child) if scenario == "lead-flow" else child.status == "RESETTING"
        defer_sequence(job, "CANCELLING" if job.payload.get("cancel_requested") else "CLEANING" if recovering else "RUNNING", "E2E_CHILD_PENDING")
    if job.payload.get("cancel_requested"):
        results.extend({"scenario": identifier, "run_id": None, "status": "SKIPPED", "completed_at": None} for identifier in selected[len(results) :])
        save_sequence(job, results=results, status="CANCELLED", completed_at=datetime.now(UTC).isoformat(), current_run_id=None, wait_reason=None)
        return
    older = select(Job.id).where(Job.kind == "E2E_SEQUENCE", Job.id < job.id, Job.status.in_(["PENDING", "RUNNING"]))
    if database.session.scalar(older.limit(1)):
        defer_sequence(job, "QUEUED", "E2E_RUNTIME_PENDING")
    actor = database.session.get(User, job.payload["requested_by"])
    if not actor or actor.role != "ADMIN":
        raise JobActionRequired("E2E_ACTOR_UNAVAILABLE")
    reason = scenario_unavailable(scenario)
    if reason:
        defer_sequence(job, "WAITING", "E2E_PREREQUISITE_PENDING", reason)
    key = sequence_child_key(job, scenario)
    try:
        if scenario == "lead-flow":
            body = {"suite": scenario, "test_ids": [], "request_key": key, "confirmed": True}
            begin_test_run(body, job.payload["requested_by"], sequence_id=job.id)
        else:
            begin_mock_run(job.payload["requested_by"], key, sequence_id=job.id, scenario=scenario)
    except HTTPException as error:
        database.session.rollback()
        if error.code not in {409, 503}:
            raise
        job = current_sequence()
        defer_sequence(job, "WAITING", "E2E_RUNTIME_PENDING" if error.code == 409 else "E2E_PREREQUISITE_PENDING", error.description)
    check_job_lease(lock=True)
    job = database.session.get(Job, g.job_envelope["id"])
    child = owned_sequence_child(job, scenario)
    if child is None:
        raise JobActionRequired("E2E_CHILD_MISSING")
    save_sequence(job, current_run_id=sequence_child_reference(scenario, child), status="RUNNING", wait_reason=None)
    raise JobDeferred("E2E_CHILD_PENDING", 2)
