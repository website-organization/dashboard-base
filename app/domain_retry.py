from datetime import UTC, datetime

from flask import abort
from sqlalchemy import select

from app.database import database
from app.models import Customer, Domain, JobLog


def prepare_domain_retry(job):
    if job.kind != "PUBLISH":
        return
    payload = job.payload
    if (
        not isinstance(payload, dict)
        or set(payload) != {"domain_id", "generation"}
        or type(payload["domain_id"]) is not int
        or not 1 <= payload["domain_id"] <= 2147483647
        or type(payload["generation"]) is not int
        or not 1 <= payload["generation"] <= 9223372036854775807
    ):
        abort(409, "Domainauftrag besitzt keinen gültigen Kontext")
    domain = database.session.get(Domain, payload["domain_id"])
    if domain is None:
        abort(409, "Domainzuordnung ist nicht mehr vorhanden")
    database.session.execute(select(Customer).where(Customer.id == domain.customer_id).with_for_update())
    domain = database.session.scalar(select(Domain).where(Domain.id == domain.id).with_for_update().execution_options(populate_existing=True))
    if domain.publish_generation != payload["generation"] or not domain.publish_request:
        abort(409, "Dieser Domainauftrag wurde durch einen neueren Stand ersetzt")
    domain.publish_request = {**domain.publish_request, "started_at": datetime.now(UTC).isoformat()}
    domain.publish_state, domain.publish_error = "QUEUED", None
    database.session.add(JobLog(job_id=job.id, event="PUBLISH:RETRY_REQUESTED"))
