from flask import g
from sqlalchemy import select

from app.agent_clarification import AgentClarification
from app.build_progress import JobLeaseLost, check_job_lease
from app.database import database
from app.job_action_required import JobActionRequired
from app.job_completed import JobCompletedWithFindings
from app.job_deferred import JobDeferred
from app.models import Customer, Job, UpdateRequest
from app.update_queue import prepare_update, update_event, update_lock, update_request
from app.website_build import create_website


def unchanged_update(progress):
    progress.verify(lock=True)
    request = database.session.get(UpdateRequest, progress.brief["update_request_id"])
    request.status, request.last_error = "UNCHANGED", None
    database.session.flush()
    progress.save("UNCHANGED")
    update_event("UNCHANGED")
    database.session.commit()


def update_problem(payload, error):
    database.session.rollback()
    try:
        request = update_request(payload)
        check_job_lease(lock=True)
        job = database.session.get(Job, g.job_envelope["id"]) if g.get("job_envelope") else None
        failed = isinstance(error, JobActionRequired) or job is not None and job.attempts >= 5
        request.status = "FAILED" if failed else "PENDING"
        request.last_error = type(error).__name__
        update_event("FAILED:" + type(error).__name__)
        database.session.commit()
    except (JobLeaseLost, JobActionRequired):
        database.session.rollback()


def update_website(payload):
    try:
        if payload.get("admin_change") is True:
            from app.admin_change_job import execute_admin_change_job

            return execute_admin_change_job(payload)
        build_id = prepare_update(payload)
        if build_id is None:
            return
        request = update_request(payload)
        identifier = database.session.scalar(select(Customer.target_id).where(Customer.id == request.customer_id))
        database.session.rollback()
        with update_lock(identifier):
            create_website({"build_id": build_id})
            request = update_request(payload)
            if request.status != "UNCHANGED":
                request.status, request.last_error = "PUSHED", None
                update_event("PUSHED")
            check_job_lease(lock=True)
            database.session.commit()
    except JobDeferred:
        raise
    except JobCompletedWithFindings:
        raise
    except AgentClarification as error:
        from app.portal_questions import wait_for_customer

        wait_for_customer(payload, error.question)
    except Exception as error:
        update_problem(payload, error)
        raise
