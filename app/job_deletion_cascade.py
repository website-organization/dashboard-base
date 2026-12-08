from flask import abort
from sqlalchemy import delete, select

from app.database import database
from app.job_context import job_query
from app.job_deletion_updates import delete_generation_update
from app.job_report_legacy import build_job_ids
from app.models import Customer, Job, JobAttempt, JobLog, Target, WebsiteBuild


def deletion_builds(build):
    customer = database.session.get(Customer, build.customer_id)
    if customer is None:
        abort(409, "Zugehöriger Kunde fehlt")
    return list(
        database.session.scalars(
            select(WebsiteBuild)
            .join(Customer, Customer.id == WebsiteBuild.customer_id)
            .where(Customer.target_id == customer.target_id, WebsiteBuild.id >= build.id)
            .order_by(WebsiteBuild.id.desc())
        )
    )


def deletion_jobs(builds, *, lock=False):
    identifiers = [identifier for build in builds for identifier in database.session.scalars(build_job_ids(build))]
    if identifiers:
        customer = database.session.get(Customer, builds[-1].customer_id)
        queued = database.session.scalars(
            job_query().where(Target.id == customer.target_id, WebsiteBuild.id.is_(None), Job.kind == "UPDATE", Job.id > min(identifiers))
        )
        identifiers.extend(job.id for job in queued)
    query = select(Job).where(Job.id.in_(identifiers)).order_by(Job.id).execution_options(populate_existing=True)
    return list(database.session.scalars(query.with_for_update() if lock else query))


def delete_unstarted_changes(builds, jobs):
    assigned = {build.update_request_id for build in builds}
    for job in jobs:
        if job.kind != "UPDATE" or job.payload["update_request_id"] in assigned:
            continue
        for model in (JobLog, JobAttempt):
            database.session.execute(delete(model).where(model.job_id == job.id))
        update_id = job.payload["update_request_id"]
        database.session.execute(delete(Job).where(Job.id == job.id))
        delete_generation_update(update_id)
