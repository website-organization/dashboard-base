from datetime import UTC

from flask import Blueprint, abort, jsonify, request
from sqlalchemy import func, select
from sqlalchemy.orm import defer

from app.access import require_role
from app.database import database
from app.mail_errors import MailConfigurationError, MailContextUnavailable, MailProviderError
from app.mail_recovery import recover_delivery
from app.models import Customer, Job, MailDelivery
from app.requests import json_body

mail = Blueprint("mail", __name__, url_prefix="/api")


@mail.get("/mail-deliveries")
@require_role("ADMIN")
def list_mail_deliveries():
    status = request.args.get("status")
    if status and status not in {"PREPARED", "SENDING", "UNCERTAIN", "SENT"}:
        abort(400, "Ungültiger Mailstatus")
    try:
        page, size = int(request.args.get("page", 1)), int(request.args.get("page_size", 25))
    except ValueError:
        abort(400, "Ungültige Mailseite")
    if page < 1 or not 1 <= size <= 100:
        abort(400, "Ungültige Mailseitengröße")
    query = select(MailDelivery).options(defer(MailDelivery.content))
    if status:
        query = query.where(MailDelivery.status == status)
    total = database.session.scalar(select(func.count()).select_from(query.subquery()))
    records = []
    for delivery in database.session.scalars(query.order_by(MailDelivery.id.desc()).offset((page - 1) * size).limit(size)):
        payload = (
            {"template": "PREVIEW", "customer_id": delivery.customer_id}
            if delivery.template == "PREVIEW"
            else {"template": "INVOICE", "invoice_id": delivery.context["invoice_id"]}
        )
        job = database.session.scalar(select(Job).where(Job.kind == "MAIL", Job.payload == payload).order_by(Job.id).limit(1))
        records.append(
            {
                "id": delivery.id,
                "customer_id": database.session.get(Customer, delivery.customer_id).access_code,
                "template": delivery.template,
                "recipient": delivery.recipient,
                "status": delivery.status,
                "message_id": delivery.message_id,
                "created_at": delivery.created_at.astimezone(UTC).isoformat(),
                "sent_at": delivery.sent_at.astimezone(UTC).isoformat() if delivery.sent_at else None,
                "last_error": delivery.last_error,
                "job_id": job.id if job else None,
                "job_status": job.status if job else None,
            }
        )
    return jsonify(items=records, total=total)


def recovery_response(delivery_id, token=None):
    try:
        return jsonify(recover_delivery(delivery_id, token))
    except (MailConfigurationError, MailProviderError):
        abort(503, "Gmail-Abgleich derzeit nicht verfügbar")
    except MailContextUnavailable:
        abort(409, "Diese E-Mail wird bereits bearbeitet")


@mail.post("/mail-deliveries/<int:delivery_id>/check")
@require_role("ADMIN")
def check_mail_delivery(delivery_id):
    json_body([])
    return recovery_response(delivery_id)


@mail.post("/mail-deliveries/<int:delivery_id>/resume")
@require_role("ADMIN")
def resume_mail_delivery(delivery_id):
    value = json_body(["resume_token", "confirmed_unsent"])
    if value.get("confirmed_unsent") is not True or not isinstance(value.get("resume_token"), str) or not value["resume_token"]:
        abort(400, "Vorherige Prüfung und ausdrückliche Bestätigung erforderlich")
    return recovery_response(delivery_id, value["resume_token"])
