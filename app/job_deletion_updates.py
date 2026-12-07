from sqlalchemy import delete, select, update

from app.database import database
from app.models import MailReceipt, PortalRequest, PortalUpload, UpdateRequest


def delete_generation_update(update_id):
    requests = list(database.session.scalars(select(PortalRequest.id).where(PortalRequest.update_request_id == update_id)))
    if requests:
        database.session.execute(update(PortalRequest).where(PortalRequest.reply_to_id.in_(requests)).values(reply_to_id=None))
        database.session.execute(delete(PortalUpload).where(PortalUpload.request_id.in_(requests)))
        database.session.execute(delete(PortalRequest).where(PortalRequest.id.in_(requests)))
    database.session.execute(update(MailReceipt).where(MailReceipt.update_request_id == update_id).values(update_request_id=None))
    database.session.execute(delete(UpdateRequest).where(UpdateRequest.id == update_id))
