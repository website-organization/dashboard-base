from sqlalchemy import String, and_, case, cast, func, select
from sqlalchemy.orm import aliased

from app.job_context import job_query
from app.models import Customer, Job, JobAttempt, JobLog, WebsiteBuild

workflow_root = aliased(Job, name="workflow_root")


def workflow_members():
    family = case(
        (and_(Job.kind == "UPDATE", Customer.id.is_not(None)), "update:" + Job.payload["update_request_id"].astext),
        (
            and_(Job.kind.in_(["BUILD", "PREVIEW"]), WebsiteBuild.id.is_not(None)),
            case(
                (WebsiteBuild.update_request_id.is_not(None), "update:" + cast(WebsiteBuild.update_request_id, String)),
                else_="build:" + cast(WebsiteBuild.id, String),
            ),
        ),
        else_="job:" + cast(Job.id, String),
    )
    attempted = select(func.min(JobAttempt.started_at)).where(JobAttempt.job_id == Job.id).correlate(Job).scalar_subquery()
    logged = select(func.min(JobLog.created_at)).where(JobLog.job_id == Job.id, JobLog.event.like("STARTED:%"))
    logged = logged.correlate(Job).scalar_subquery()
    started = func.least(attempted, logged, Job.started_at)
    return (
        job_query()
        .with_only_columns(
            Job.id.label("job_id"),
            Job.kind,
            Job.status,
            Job.finished_at,
            func.min(Job.id).over(partition_by=family).label("root_id"),
            func.min(started).over(partition_by=family).label("workflow_started_at"),
            func.row_number().over(partition_by=(family, Job.kind), order_by=Job.id.desc()).label("kind_rank"),
        )
        .subquery()
    )


def workflow_index():
    members = workflow_members()
    priority = case(
        (members.c.status == "RUNNING", 0),
        (and_(members.c.status == "PENDING", members.c.kind != "PREVIEW"), 1),
        (members.c.status == "FAILED", 2),
        (members.c.status == "PENDING", 3),
        (members.c.status == "CANCELLED", 4),
        else_=5,
    )
    ranked = (
        select(
            members.c.job_id,
            members.c.root_id,
            members.c.workflow_started_at,
            func.row_number()
            .over(partition_by=members.c.root_id, order_by=(priority, members.c.finished_at.desc().nullslast(), members.c.job_id.desc()))
            .label("workflow_rank"),
        )
        .where(members.c.kind_rank == 1)
        .subquery()
    )
    return select(ranked.c.job_id, ranked.c.root_id, ranked.c.workflow_started_at).where(ranked.c.workflow_rank == 1).subquery()


def workflow_query():
    index = workflow_index()
    return (
        job_query()
        .join(index, index.c.job_id == Job.id)
        .join(workflow_root, workflow_root.id == index.c.root_id)
        .add_columns(workflow_root, index.c.workflow_started_at)
    )
