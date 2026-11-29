from sqlalchemy import and_, case

from app.models import Job

continuing_reasons = {
    "SOURCE_FUNCTIONS_PENDING",
    "SOURCE_INTERACTIONS_PENDING",
    "SOURCE_AUDIT_PENDING",
    "SOURCE_AUDIT_DEPENDENCIES",
    "ACCEPTANCE_CORRECTION_PENDING",
    "ACCEPTANCE_PREREQUISITES_PENDING",
    "PUBLICATION_PENDING",
    "HEALTH_BUSY",
    "UPDATE_REFERENCE_CAPTURE_PENDING",
    "UPDATE_INTERACTIONS_PENDING",
}
website_kinds = {"BUILD", "PREVIEW", "UPDATE"}


def displayed_status(job):
    if (
        job.status == "PENDING"
        and job.kind in website_kinds
        and not job.paused
        and job.started_at is not None
        and job.wait_reason in continuing_reasons
    ):
        return "RUNNING"
    return job.status


def displayed_status_expression():
    continuing = and_(
        Job.status == "PENDING",
        Job.kind.in_(website_kinds),
        Job.paused.is_(False),
        Job.started_at.is_not(None),
        Job.wait_reason.in_(continuing_reasons),
    )
    return case((continuing, "RUNNING"), else_=Job.status)
