import hashlib

from sqlalchemy import select

from app.agent_files import website_slug
from app.database import database
from app.job_action_required import JobActionRequired
from app.mail_incoming_content import incoming_content
from app.models import MailReceipt, UpdateRequest


class UpdateAuthorizationError(JobActionRequired):
    pass


def authorized_update(request):
    if request.message_id.startswith("portal:"):
        from app.portal_updates import authorized_portal_update

        try:
            return authorized_portal_update(request)
        except ValueError:
            raise UpdateAuthorizationError("Unveränderter autorisierter Portalauftrag fehlt") from None
    receipt = database.session.scalar(select(MailReceipt).where(MailReceipt.update_request_id == request.id))
    if (
        not receipt
        or receipt.status != "ACCEPTED"
        or receipt.customer_id != request.customer_id
        or not isinstance(receipt.content, bytes)
        or not 0 < len(receipt.content) <= 8 * 1024 * 1024
        or receipt.content_sha256 != hashlib.sha256(receipt.content).hexdigest()
        or request.message_id != "gmail:" + hashlib.sha256((receipt.account + "\0" + receipt.provider_id).encode()).hexdigest()
    ):
        raise UpdateAuthorizationError("Unveränderter Nachweis der autorisierten Änderungsnachricht fehlt")
    try:
        parsed = incoming_content(receipt.content, legacy=True)
    except ValueError:
        raise UpdateAuthorizationError("Gespeicherte Änderungsnachricht ist ungültig") from None
    candidates = [code for code in parsed[2] if hashlib.sha256(code.encode()).hexdigest() == receipt.authorization_digest] if parsed else []
    if (
        parsed is None
        or len(candidates) != 1
        or parsed[0] != receipt.sender
        or request.content != parsed[1].replace(candidates[0], "[Kunden-ID bestätigt]")
    ):
        raise UpdateAuthorizationError("Kunden-ID oder Änderungsinhalt stimmt nicht mit der autorisierten Nachricht überein")
    return receipt


def update_brief(build, customer):
    request = database.session.get(UpdateRequest, build.update_request_id)
    if not request or request.customer_id != customer.id:
        raise UpdateAuthorizationError("Änderungsauftrag gehört nicht zu dieser Website")
    receipt = authorized_update(request)
    slug = website_slug(customer.slug)
    brief = {
        "slug": slug,
        "update_request_id": request.id,
        "requested_changes": request.content,
        "message_sha256": receipt.content_sha256,
        "allowed_directory": f"all_websites/{slug}/",
    }
    from app.admin_change_identity import admin_change_job_id

    if identifier := admin_change_job_id(build.id):
        brief["admin_change_job_id"] = identifier
    if request.message_id.startswith("portal:"):
        from app.portal_updates import stored_uploads

        brief["portal_request"] = True
        brief["documents"] = [
            {"name": value["filename"], "text": value["extracted_text"]} for value in stored_uploads(receipt) if value["extracted_text"] is not None
        ]
    return brief
