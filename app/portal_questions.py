import re

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.models import PortalRequest, UpdateRequest, WebsiteBuild
from app.update_context import authorized_update
from app.update_queue import update_event, update_request


def reply_identifier(value):
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", value) or int(value) > 2147483647:
        raise ValueError("Die Rückfrage ist ungültig. Bitte laden Sie die Seite neu.")
    return int(value)


def wait_for_customer(payload, question):
    database.session.rollback()
    update = update_request(payload)
    record = database.session.scalar(select(PortalRequest).where(PortalRequest.update_request_id == update.id).with_for_update())
    if record is None or record.customer_id != update.customer_id:
        raise ValueError("Die Rückfrage gehört nicht zu einem Portalauftrag")
    check_job_lease(lock=True)
    authorized_update(update)
    record.question = question
    update.status, update.last_error = "WAITING_REPLY", None
    build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.update_request_id == update.id))
    if build:
        build.status = "WAITING_REPLY"
    update_event("WAITING_REPLY")
    database.session.commit()


def reply_context(customer, prompt, identifier):
    if identifier is None:
        return prompt, None
    if type(identifier) is not int or not 1 <= identifier <= 2147483647:
        raise ValueError("Die Rückfrage ist ungültig")
    record = database.session.scalar(select(PortalRequest).where(PortalRequest.id == identifier, PortalRequest.customer_id == customer.id))
    update = database.session.get(UpdateRequest, record.update_request_id) if record else None
    if not record or not record.question or update.status not in {"WAITING_REPLY", "ANSWERED"}:
        raise ValueError("Diese Rückfrage ist nicht mehr offen")
    content = update.content + "\nRückfrage: " + record.question + "\nAntwort: " + prompt
    if len(content) > 32000:
        raise ValueError("Bitte fassen Sie den Auftrag in einer neuen Änderung zusammen")
    return content, record
