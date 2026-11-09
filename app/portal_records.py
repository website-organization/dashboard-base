from sqlalchemy import select

from app.database import database
from app.models import PortalRequest, PortalUpload, UpdateRequest


def request_record(record, update, uploads):
    return {
        "id": record.id,
        "prompt": record.prompt,
        "status": update.status,
        "question": record.question,
        "created_at": record.created_at.isoformat(),
        "reply_to_id": record.reply_to_id,
        "uploads": uploads,
    }


def customer_requests(customer):
    records = database.session.execute(
        select(PortalRequest, UpdateRequest)
        .join(UpdateRequest)
        .where(PortalRequest.customer_id == customer.id)
        .order_by(PortalRequest.id.desc())
        .limit(50)
    ).all()
    uploads = {}
    if records:
        query = select(PortalUpload.id, PortalUpload.request_id, PortalUpload.filename, PortalUpload.content_type)
        for identifier, request_id, filename, mime in database.session.execute(
            query.where(PortalUpload.request_id.in_([record.id for record, _ in records])).order_by(PortalUpload.id)
        ):
            uploads.setdefault(request_id, []).append(
                {"id": identifier, "name": filename, "content_type": mime, "url": "/portal/uploads/" + str(identifier)}
            )
    return [request_record(record, update, uploads.get(record.id, [])) for record, update in records]
