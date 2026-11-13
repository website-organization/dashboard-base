import hashlib
from email import policy
from email.parser import BytesParser
from io import BytesIO

from flask import abort, send_file


def stored_message(delivery):
    if not delivery.content or hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256:
        abort(503, "Der gespeicherte Nachrichteninhalt ist nicht unverändert verfügbar.")
    return BytesParser(policy=policy.default).parsebytes(delivery.content)


def attachment_parts(message):
    attached = {id(part) for part in message.iter_attachments()}
    return [(index, part) for index, part in enumerate(message.walk()) if id(part) in attached or part.get_content_disposition() == "attachment"]


def attachment_records(delivery, message):
    result = []
    for index, part in attachment_parts(message):
        content = part.get_payload(decode=True) or b""
        pdf = part.get_content_type() == "application/pdf" and isinstance(content, bytes) and content.startswith(b"%PDF-")
        result.append(
            {
                "filename": part.get_filename() or "Anhang",
                "content_type": part.get_content_type(),
                "size": len(content),
                "url": f"/api/mail-deliveries/{delivery.id}/attachments/{index}" if pdf else None,
            }
        )
    return result


def mail_attachment(delivery, index):
    part = dict(attachment_parts(stored_message(delivery))).get(index)
    if part is None or part.get_content_type() != "application/pdf":
        abort(404, "PDF-Anhang nicht gefunden")
    content = part.get_payload(decode=True)
    if not isinstance(content, bytes) or not content.startswith(b"%PDF-"):
        abort(404, "PDF-Anhang nicht verfügbar")
    return send_file(BytesIO(content), mimetype="application/pdf", download_name=f"E-Mail-{delivery.id}-{index}.pdf", etag=False)
