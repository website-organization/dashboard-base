import hashlib
from email import policy
from email.parser import BytesParser

from sqlalchemy import select

from app.database import database
from app.models import MailDelivery


def delivery_pdfs(delivery):
    if delivery.status != "SENT" or not delivery.sent_at or not delivery.content:
        return []
    if hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256:
        return []
    message = BytesParser(policy=policy.default).parsebytes(delivery.content)
    result = []
    for index, part in enumerate(message.walk()):
        if part.is_multipart() or part.get_content_type() != "application/pdf" or part.get_content_disposition() != "attachment":
            continue
        content = part.get_payload(decode=True)
        if isinstance(content, bytes) and content.startswith(b"%PDF-"):
            result.append((index, part.get_filename() or "Dokument.pdf", content))
    return result


def customer_documents(customer):
    query = select(MailDelivery).where(
        MailDelivery.customer_id == customer.id, MailDelivery.status == "SENT", MailDelivery.template.in_(["PREVIEW", "INVOICE"])
    )
    documents = []
    for delivery in database.session.scalars(query.order_by(MailDelivery.sent_at.desc(), MailDelivery.id.desc())):
        for index, filename, content in delivery_pdfs(delivery):
            documents.append(
                {
                    "kind": "OFFER" if delivery.template == "PREVIEW" else "INVOICE",
                    "filename": filename,
                    "sent_at": delivery.sent_at.isoformat(),
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "url": f"/api/admin/customers/{customer.access_code}/documents/{delivery.id}/{index}",
                }
            )
    return documents
