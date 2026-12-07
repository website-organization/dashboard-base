from datetime import UTC, datetime

from sqlalchemy import func, select

from app.database import database
from app.job_compact_review import job_review
from app.job_phase_timing import phase_timing_windows
from app.models import JobLog, JobReport
from app.models.runtime_sessions import RuntimeSession


def retry_pause_intervals(build):
    if build is None:
        return []
    review = job_review(build)
    report = review.get("pipeline")
    if report is None:
        report = database.session.scalar(select(JobReport.report).where(JobReport.build_id == build.id)) or {}
    windows = [
        window
        for iteration in report.get("rounds", [])
        for phase in iteration.get("phases", {}).values()
        for window in phase.get("previous_windows", [])
        if window.get("activities") == []
    ]
    windows.extend(window for history in review.get("phase_time_history", {}).values() for window in history if window.get("activities") == [])
    return [
        {"start": window["started_at"], "end": window["finished_at"], "live": False}
        for window in windows
        if window.get("started_at") and window.get("finished_at")
    ]


def job_timing(identifiers, build=None):
    now = datetime.now(UTC)
    sessions = list(database.session.scalars(select(RuntimeSession).order_by(RuntimeSession.started_at)))
    online = []
    for session in sessions:
        live = session.stopped_at is None and (now - session.heartbeat_at).total_seconds() <= 3
        online.append(
            {
                "start": session.started_at.isoformat(),
                "end": (session.stopped_at or session.heartbeat_at).isoformat(),
                "live": live,
            }
        )
    paused, opened = [], None
    logs = database.session.scalars(
        select(JobLog)
        .where(JobLog.job_id.in_(identifiers), JobLog.event.in_(("MANUAL_PAUSE", "MANUAL_RESUME", "MANUAL_CANCEL")))
        .order_by(JobLog.created_at, JobLog.id)
    )
    for log in logs:
        if log.event == "MANUAL_PAUSE":
            opened = opened or log.created_at.isoformat()
        elif opened:
            paused.append({"start": opened, "end": log.created_at.isoformat(), "live": False})
            opened = None
    if opened:
        paused.append({"start": opened, "end": now.isoformat(), "live": True})
    paused.extend(retry_pause_intervals(build))
    return {
        "observed_at": now.isoformat(),
        "tracked_from": database.session.scalar(select(func.min(RuntimeSession.started_at))).isoformat() if sessions else None,
        "online": online,
        "paused": paused,
        "phase_windows": phase_timing_windows(build),
    }
