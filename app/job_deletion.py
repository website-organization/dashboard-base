import logging

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from app.build_progress import BuildAlreadyRunning, build_lock
from app.database import database
from app.job_context import job_query
from app.job_deferred import JobDeferred
from app.job_deletion_cascade import delete_unstarted_changes, deletion_builds, deletion_jobs
from app.job_deletion_children import generation_child_jobs
from app.job_deletion_exports import delete_generation_exports
from app.job_deletion_files import delete_generation_files
from app.job_deletion_git import finish_generation_deletion, generation_deletion_git, remove_generation_references
from app.job_deletion_records import delete_generation_records, other_customer_builds
from app.job_deletion_request import lock_deletion_customer
from app.job_deletion_source import delete_generation_source
from app.job_report_legacy import build_job_ids
from app.models import AuditLog, Job, JobLog
from app.update_queue import update_lock

logger = logging.getLogger(__name__)


def delete_generation_job(identifier):
    row = database.session.execute(job_query().where(Job.id == identifier)).first()
    if row is None:
        return
    build = row[4]
    if build is None:
        raise ValueError("Website-Erstellung fehlt")
    builds = deletion_builds(build)
    jobs = deletion_jobs(builds)
    if any(job.status in {"RUNNING", "PENDING"} or job.wait_reason != "DELETE_REQUESTED" for job in jobs):
        raise ValueError("Auftragsfolge ist nicht vollständig zum Löschen freigegeben")
    delete_unstarted_changes(builds, jobs)
    for entry in builds:
        delete_generation_build(entry)


def delete_generation_build(build):
    jobs = list(database.session.scalars(select(Job).where(Job.id.in_(build_job_ids(build))).order_by(Job.id).with_for_update(skip_locked=True)))
    identifiers = [job.id for job in jobs]
    expected = list(database.session.scalars(build_job_ids(build)))
    if not identifiers or set(identifiers) != set(expected):
        raise BuildAlreadyRunning("Auftragsfamilie wird bereits bearbeitet")
    if any(job.status in {"RUNNING", "PENDING"} or job.wait_reason != "DELETE_REQUESTED" for job in jobs):
        raise ValueError("Website-Auftrag ist nicht vollständig zum Löschen freigegeben")
    customer = lock_deletion_customer(build)
    with update_lock(customer.target_id), build_lock(build.id), generation_deletion_git(build) as (repository, checkpoint):
        identifiers.extend(generation_child_jobs(build))
        remaining = other_customer_builds(build)
        delete_generation_source(build, customer, remaining)
        delete_generation_exports(build, customer, remaining)
        delete_generation_files(build, remaining, repository, checkpoint)
        remove_generation_references(repository, build.id)
        delete_generation_records(build, identifiers, customer, remaining)
        database.session.add(AuditLog(action="DELETE_GENERATION_COMPLETED", entity=str(min(identifiers))))
        database.session.commit()
        finish_generation_deletion(repository, build.id)


def delete_requested_jobs():
    identifiers = list(database.session.scalars(select(Job.id).where(Job.wait_reason == "DELETE_REQUESTED").order_by(Job.id).limit(20)))
    database.session.rollback()
    for identifier in identifiers:
        try:
            delete_generation_job(identifier)
        except (BuildAlreadyRunning, JobDeferred):
            database.session.rollback()
        except (OSError, ValueError, KeyError, RuntimeError, HTTPException, SQLAlchemyError) as error:
            database.session.rollback()
            row = database.session.execute(job_query().where(Job.id == identifier)).first()
            related = [job.id for job in deletion_jobs(deletion_builds(row[4]))] if row and row[4] else [identifier]
            for job in database.session.scalars(select(Job).where(Job.id.in_(related))):
                job.wait_reason = "DELETE_FAILED"
                database.session.add(JobLog(job_id=job.id, event="DELETE_FAILED:" + type(error).__name__))
            database.session.commit()
            logger.error("Website-Auftrag %s konnte nicht vollständig gelöscht werden: %s", identifier, str(error))
