from flask import abort
from sqlalchemy import func, select

from app.database import database
from app.e2e_history import active_statuses, history_query, history_summary
from app.e2e_scenarios import scenario_unavailable, scenarios
from app.models import Job
from app.pagination import requested_page


def sequence_record(job):
    payload = job.payload
    status = (
        "FAILED"
        if job.status == "FAILED"
        else "CANCELLING"
        if payload.get("cancel_requested") and not payload.get("completed_at")
        else payload["status"]
    )
    query = history_query()
    current = database.session.execute(select(query).where(query.c.id == payload.get("current_run_id"))).one_or_none()
    return {
        "id": job.id,
        "status": status,
        "requested_at": payload["requested_at"],
        "completed_at": payload.get("completed_at"),
        "test_ids": payload["test_ids"],
        "results": payload["results"],
        "current_run": history_summary(current) if current else None,
        "wait_reason": payload.get("wait_reason"),
        "error": job.last_error,
    }


def sequence_by_id(identifier):
    if type(identifier) is not int or not 1 <= identifier <= 2147483647:
        abort(404)
    job = database.session.get(Job, identifier)
    if not job or job.kind != "E2E_SEQUENCE":
        abort(404)
    return sequence_record(job)


def sequence_page():
    page, size = requested_page()
    query = select(Job).where(Job.kind == "E2E_SEQUENCE")
    jobs = database.session.scalars(query.order_by(Job.id.desc()).offset((page - 1) * size).limit(size)).all()
    active = database.session.scalars(query.where(Job.status.in_(["PENDING", "RUNNING"])).order_by(Job.id)).all()
    total = database.session.scalar(select(func.count()).select_from(query.subquery()))
    return {
        "items": [sequence_record(job) for job in jobs],
        "active": [sequence_record(job) for job in active],
        "total": total,
        "page": page,
        "page_size": size,
    }


def e2e_catalog():
    query = history_query()
    tests = []
    for identifier, definition in scenarios.items():
        last = database.session.execute(
            select(query)
            .where(query.c.scenario == identifier, query.c.status.not_in(active_statuses))
            .order_by(query.c.requested_at.desc(), query.c.id.desc())
            .limit(1)
        ).one_or_none()
        reason = scenario_unavailable(identifier)
        tests.append(
            {
                "id": identifier,
                **definition,
                "ready": reason is None,
                "unavailable_reason": reason,
                "last_run": history_summary(last) if last else None,
            }
        )
    return {"tests": tests}
