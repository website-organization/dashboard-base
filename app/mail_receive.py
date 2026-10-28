import base64
import hashlib
from datetime import UTC, datetime
from urllib.parse import quote

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.demo_access import customer_demo_expired
from app.gmail_client import GmailClient
from app.mail_delivery import mail_lock
from app.mail_errors import MailContextUnavailable, MailProviderError
from app.mail_inbox_state import provider_identifier
from app.mail_incoming_content import MailContentRejected, incoming_content
from app.mail_sync import account_payload
from app.models import AuditLog, Customer, Mailbox, MailReceipt, UpdateRequest
from app.queue import enqueue


def incoming_message(client, identifier):
    message = client.request("messages/" + quote(identifier, safe=""), query={"format": "raw"})
    try:
        if message.get("id") != identifier or not isinstance(message.get("labelIds", []), list):
            raise ValueError()
        if any(not isinstance(label, str) for label in message.get("labelIds", [])):
            raise ValueError()
        timestamp = message["internalDate"]
        if not isinstance(timestamp, str) or not timestamp.isascii() or not timestamp.isdecimal() or len(timestamp) > 16:
            raise ValueError()
        received = datetime.fromtimestamp(int(timestamp) / 1000, UTC)
        encoded = message["raw"]
        content = base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
        return received, set(message.get("labelIds", [])), content
    except (KeyError, ValueError, TypeError, OSError, OverflowError):
        raise MailProviderError() from None


def accept_content(receipt, content):
    try:
        parsed = incoming_content(content)
        if parsed is None:
            receipt.status, receipt.reason = "IGNORED", "AUTOMATED"
            return
        sender, text, candidates = parsed
        customers = (
            list(database.session.scalars(select(Customer).where(Customer.access_code.in_(candidates)).with_for_update())) if candidates else []
        )
        if not customers:
            receipt.status, receipt.reason = "IGNORED", "NO_CUSTOMER_ID"
            return
        if len(customers) != 1:
            raise MailContentRejected("AMBIGUOUS_CUSTOMER_ID")
        customer = customers[0]
        if customer_demo_expired(customer):
            receipt.status, receipt.reason = "IGNORED", "DEMO_EXPIRED"
            return
        request = UpdateRequest(
            customer_id=customer.id,
            message_id="gmail:" + hashlib.sha256((receipt.account + "\0" + receipt.provider_id).encode()).hexdigest(),
            content=text.replace(customer.access_code, "[Kunden-ID bestätigt]"),
        )
        database.session.add(request)
        database.session.flush()
        receipt.customer_id, receipt.update_request_id = customer.id, request.id
        receipt.authorization_digest = hashlib.sha256(customer.access_code.encode()).hexdigest()
        receipt.status, receipt.sender = "ACCEPTED", sender
        receipt.content = content
        enqueue("UPDATE", f"mail-update:{request.id}", {"update_request_id": request.id})
    except MailContentRejected as error:
        receipt.status, receipt.reason = "REJECTED", str(error)


def receive_mail(payload):
    account = account_payload(payload, {"account", "message_id"})
    identifier = provider_identifier(payload["message_id"])
    with mail_lock("receive:" + account + ":" + identifier):
        receipt = database.session.scalar(select(MailReceipt).where(MailReceipt.account == account, MailReceipt.provider_id == identifier))
        if receipt:
            return
        check_job_lease()
        mailbox = database.session.get(Mailbox, account)
        if mailbox is None:
            raise MailContextUnavailable("Postfach wurde noch nicht synchronisiert")
        client = GmailClient()
        if client.email != account:
            raise MailContextUnavailable("Nachricht gehört zu einem anderen Postfach")
        receipt = MailReceipt(account=account, provider_id=identifier, status="IGNORED")
        try:
            received, labels, content = incoming_message(client, identifier)
            receipt.received_at, receipt.content_sha256 = received, hashlib.sha256(content).hexdigest()
            if received < mailbox.activated_at:
                receipt.reason = "BEFORE_ACTIVATION"
            elif labels & {"SENT", "DRAFT", "SPAM", "TRASH"}:
                receipt.reason = "OUTGOING_OR_EXCLUDED"
            else:
                accept_content(receipt, content)
        except MailProviderError as error:
            if error.status != 404:
                raise
            receipt.status, receipt.reason = "GONE", "PROVIDER_MESSAGE_NOT_FOUND"
        check_job_lease(lock=True)
        database.session.add(receipt)
        database.session.flush()
        database.session.add(AuditLog(action="MAIL_RECEIVED", entity="receipt:" + str(receipt.id)))
        database.session.commit()
