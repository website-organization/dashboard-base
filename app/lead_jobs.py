import hashlib
import json

from sqlalchemy import select

from app.agent_context import AgentRequestError, build_context
from app.database import database
from app.job_history import cancel_job, requeue_job
from app.models import Customer, Job, JobLog, WebsiteBuild


def initial_build(customer):
    return database.session.scalar(
        select(WebsiteBuild)
        .where(WebsiteBuild.customer_id == customer.id, WebsiteBuild.update_request_id.is_(None))
        .order_by(WebsiteBuild.id.desc())
        .limit(1)
    )


def pause_lead_jobs(target):
    customer = database.session.scalar(select(Customer).where(Customer.target_id == target.id))
    if customer is None:
        return
    build = initial_build(customer)
    keys = ["initial-build:" + customer.id, "preview-mail:" + customer.id]
    if build:
        keys.append("preview-build:" + str(build.id))
    jobs = database.session.scalars(select(Job).where(Job.deduplication_key.in_(keys)).order_by(Job.id).with_for_update()).all()
    for job in jobs:
        if job.status in {"PENDING", "RUNNING", "FAILED"}:
            cancel_job(job, "LEAD_DECISION_REVOKED")
            database.session.add(JobLog(job_id=job.id, event="CANCELLED:LEAD_DECISION_REVOKED"))


def reset_lead_job(job):
    requeue_job(job)
    database.session.add(JobLog(job_id=job.id, event="CONSENT_RESTORED"))


def resume_lead_build(customer, build):
    key = "initial-build:" + customer.id
    job = database.session.scalar(select(Job).where(Job.deduplication_key == key).with_for_update())
    if not job:
        return build
    if build.review and build.review.get("request"):
        try:
            brief = build_context({"build_id": build.id})[1]
            expected = hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        except AgentRequestError:
            expected = build.review["request"]
        if expected != build.review["request"]:
            build = WebsiteBuild(customer_id=customer.id)
            database.session.add(build)
            database.session.flush()
            customer.preview_status = "PENDING"
            job.payload = {"build_id": build.id}
            reset_lead_job(job)
    keys = [key, "preview-build:" + str(build.id)]
    for pending in database.session.scalars(select(Job).where(Job.deduplication_key.in_(keys)).order_by(Job.id).with_for_update()):
        if pending.status == "CANCELLED" and pending.last_error == "LEAD_DECISION_REVOKED":
            reset_lead_job(pending)
    return build
