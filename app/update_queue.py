from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from flask import g
from sqlalchemy import String, cast, literal, select, text

from app.build_progress import check_job_lease
from app.database import database
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.models import Customer, Job, JobLog, MailReceipt, UpdateRequest, WebsiteBuild
from app.update_context import UpdateAuthorizationError, authorized_update


class UpdateUnavailable(JobActionRequired):
    pass


def update_request(payload):
    if (
        not isinstance(payload, dict)
        or set(payload) != {"update_request_id"}
        or type(payload["update_request_id"]) is not int
        or not 1 <= payload["update_request_id"] <= 2147483647
    ):
        raise UpdateAuthorizationError("Eindeutiger Änderungsauftrag erforderlich")
    request = database.session.get(UpdateRequest, payload["update_request_id"])
    if not request:
        raise UpdateAuthorizationError("Änderungsauftrag fehlt")
    return request


def update_event(event):
    envelope = g.get("job_envelope")
    if envelope:
        database.session.add(JobLog(job_id=envelope["id"], event="UPDATE:" + event))


@contextmanager
def update_lock(identifier):
    with database.engine.connect() as connection:
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(805126, :identifier)"), {"identifier": identifier})
        connection.commit()
        if not acquired:
            raise JobDeferred("UPDATE_BUSY", 15)
        try:
            yield
        finally:
            try:
                connection.execute(text("SELECT pg_advisory_unlock(805126, :identifier)"), {"identifier": identifier})
                connection.commit()
            except Exception:
                connection.invalidate()
                raise


def prepare_update(payload):
    database.session.expire_all()
    check_job_lease()
    request = update_request(payload)
    customer = database.session.scalar(select(Customer).where(Customer.id == request.customer_id).with_for_update())
    request = database.session.scalar(
        select(UpdateRequest).where(UpdateRequest.id == request.id).with_for_update().execution_options(populate_existing=True)
    )
    authorized_update(request)
    build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.update_request_id == request.id))
    if build and build.status in {"PUSHED", "UNCHANGED"}:
        request.status, request.last_error = build.status, None
        check_job_lease(lock=True)
        database.session.commit()
        return None
    started = request.started_at or datetime.now(UTC)
    request.started_at = started
    if datetime.now(UTC) - started > timedelta(hours=2):
        raise UpdateUnavailable("Änderungsauftrag hat sein Bearbeitungszeitlimit überschritten")
    previous = database.session.scalar(
        select(UpdateRequest.id)
        .join(MailReceipt, MailReceipt.update_request_id == UpdateRequest.id)
        .join(Job, Job.deduplication_key == literal("mail-update:") + cast(UpdateRequest.id, String))
        .where(
            UpdateRequest.customer_id == customer.id,
            UpdateRequest.id < request.id,
            UpdateRequest.status.in_(["PENDING", "BUILDING"]),
            MailReceipt.status == "ACCEPTED",
            Job.kind == "UPDATE",
            Job.status.in_(["PENDING", "RUNNING"]),
        )
    )
    if previous:
        check_job_lease(lock=True)
        database.session.commit()
        raise JobDeferred("UPDATE_ORDER_PENDING", 15)
    if build is None:
        build = WebsiteBuild(customer_id=customer.id, update_request_id=request.id)
        database.session.add(build)
        database.session.flush()
        update_event("BUILD_CREATED:" + str(build.id))
    request.status, request.last_error = "BUILDING", None
    check_job_lease(lock=True)
    database.session.commit()
    return build.id
