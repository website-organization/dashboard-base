import re
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from flask import abort, request
from sqlalchemy import String, case, cast, func, literal, select, union_all

from app.database import database
from app.e2e_progress import run_progress
from app.mock_step_plan import website_scenarios
from app.models import Job, MockRun
from app.pagination import requested_page

active_statuses = {"QUEUED", "RUNNING", "RESETTING", "CANCELLING"}
history_statuses = {*active_statuses, "PASSED", "FAILED", "CANCELLED"}


def history_query():
    report = Job.payload["report"]
    lead_status = case(
        (Job.status == "FAILED", "FAILED"),
        ((Job.payload["cancel_requested"].as_boolean().is_(True)) & report["completed_at"].as_string().is_(None), "CANCELLING"),
        (report["status"].as_string().in_(history_statuses - {"RESETTING"}), report["status"].as_string()),
        (Job.status == "RUNNING", "RUNNING"),
        (Job.status == "PENDING", "QUEUED"),
        else_="FAILED",
    )
    website_status = case(((MockRun.status == "FAILED") & (MockRun.error == "ADMIN_CANCELLED"), "CANCELLED"), else_=MockRun.status)
    return union_all(
        select(
            (literal("lead-") + cast(Job.id, String)).label("id"),
            literal("lead-flow").label("scenario"),
            lead_status.label("status"),
            Job.created_at.label("requested_at"),
            Job.finished_at.label("completed_at"),
        ).where(Job.kind == "ADMIN_TEST", Job.payload["suite"].as_string() == "lead-flow"),
        select(
            (literal("website-") + MockRun.id).label("id"),
            func.coalesce(MockRun.report["scenario"].as_string(), "website-flow").label("scenario"),
            website_status.label("status"),
            MockRun.created_at.label("requested_at"),
            MockRun.completed_at.label("completed_at"),
        ).where(~MockRun.report.has_key("interactive")),
    ).subquery()


def history_filters(query):
    filters = []
    for key, allowed in [("scenario", {"lead-flow", *website_scenarios}), ("status", history_statuses)]:
        value = request.args.get(key, "ALL")
        if value != "ALL":
            if value not in allowed:
                abort(400, "Unbekannter Test- oder Ergebnisfilter")
            filters.append(query.c[key] == value)
    bounds = []
    for name in ["from_date", "to_date"]:
        value = request.args.get(name)
        if value is None:
            bounds.append(None)
            continue
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError()
            day = datetime.strptime(value, "%Y-%m-%d").date()
            bounds.append(day)
            if name == "to_date":
                day += timedelta(days=1)
            boundary = datetime.combine(day, time.min, ZoneInfo("Europe/Berlin"))
            filters.append(query.c.requested_at >= boundary if name == "from_date" else query.c.requested_at < boundary)
        except (ValueError, OverflowError):
            abort(400, "Gültiges Datum im Format JJJJ-MM-TT erforderlich")
    if all(bounds) and bounds[0] > bounds[1]:
        abort(400, "Zeitraumbeginn muss vor dem Zeitraumende liegen")
    return filters


def history_summary(row):
    record = {key: value.isoformat() if isinstance(value, datetime) else value for key, value in row._mapping.items()}
    record["progress"] = run_progress(record["scenario"], record["id"], record["status"])
    return record


def e2e_history():
    page, size = requested_page()
    query = history_query()
    filters = history_filters(query)
    entries = database.session.execute(
        select(query).where(*filters).order_by(query.c.requested_at.desc(), query.c.id.desc()).offset((page - 1) * size).limit(size)
    ).all()
    active = database.session.execute(select(query).where(query.c.status.in_(active_statuses)).order_by(query.c.requested_at)).all()
    total = database.session.scalar(select(func.count()).select_from(query).where(*filters))
    return {
        "items": [history_summary(row) for row in entries],
        "active": [history_summary(row) for row in active],
        "total": total,
        "page": page,
        "page_size": size,
    }
