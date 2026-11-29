from sqlalchemy import select

from app.database import database
from app.models import JobAttempt, JobLog


def log_records(identifiers):
    records = database.session.scalars(select(JobLog).where(JobLog.job_id.in_(identifiers)).order_by(JobLog.created_at, JobLog.id))
    return [
        {"event": (f"#{record.job_id} · " if len(identifiers) > 1 else "") + record.event, "created_at": record.created_at.isoformat()}
        for record in records
    ]


def activity_records(identifiers):
    records = database.session.scalars(select(JobAttempt).where(JobAttempt.job_id.in_(identifiers)).order_by(JobAttempt.started_at, JobAttempt.id))
    return {
        "attempts": [
            {
                "number": number if len(identifiers) > 1 else item.number,
                "started_at": item.started_at.isoformat(),
                "ended_at": item.ended_at.isoformat() if item.ended_at else None,
                "result": item.result,
                "error": item.error,
                "legacy": item.legacy,
            }
            for number, item in enumerate(records, 1)
        ],
        "logs": log_records(identifiers),
    }
