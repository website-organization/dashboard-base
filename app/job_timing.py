from datetime import UTC, datetime

from sqlalchemy import func, select

from app.database import database
from app.models import JobLog
from app.models.runtime_sessions import RuntimeSession


def job_timing(identifiers):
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
    return {
        "observed_at": now.isoformat(),
        "tracked_from": database.session.scalar(select(func.min(RuntimeSession.started_at))).isoformat() if sessions else None,
        "online": online,
        "paused": paused,
    }
