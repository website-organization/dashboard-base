from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.orm import aliased

from app.models import Customer, Job, UpdateRequest, WebsiteBuild


def demo_jobs(customer_id, updating=None):
    build, history = aliased(WebsiteBuild), aliased(WebsiteBuild)
    latest = (
        select(func.max(history.id)).where(history.customer_id == customer_id, history.status != "UNCHANGED").correlate(Customer).scalar_subquery()
    )
    build_work = select(build.id).where(
        build.customer_id == customer_id,
        build.id == latest,
        cast(build.id, String) == Job.payload["build_id"].astext,
        or_(and_(Job.kind == "BUILD", build.status.not_in(["PUSHED", "UNCHANGED"])), and_(Job.kind == "PREVIEW", build.status == "PUSHED")),
    )
    if updating is not None:
        build_work = build_work.where(build.update_request_id.is_not(None) if updating else build.update_request_id.is_(None))
    update_work = select(UpdateRequest.id).where(
        UpdateRequest.customer_id == customer_id,
        cast(UpdateRequest.id, String) == Job.payload["update_request_id"].astext,
        UpdateRequest.status.in_(["PENDING", "BUILDING"]),
        Job.kind == "UPDATE",
    )
    work = build_work.correlate(Job, Customer).exists()
    if updating is not False:
        work = or_(work, update_work.correlate(Job, Customer).exists())
    return select(Job).where(Job.status.in_(["PENDING", "RUNNING"]), work)
