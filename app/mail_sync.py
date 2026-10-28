from datetime import UTC, datetime, timedelta

from flask import g

from app.build_progress import check_job_lease
from app.database import database
from app.gmail_client import GmailClient
from app.mail_delivery import mail_lock
from app.mail_errors import MailContextUnavailable, MailProviderError
from app.mail_inbox_state import history_identifier, mailbox_state, queue_received_mail
from app.models import Job


def account_payload(payload, fields):
    if not isinstance(payload, dict) or set(payload) != fields or not isinstance(payload.get("account"), str):
        raise MailContextUnavailable("Eindeutig zugeordnetes Postfach erforderlich")
    return payload["account"]


def history_page(client, mailbox):
    query = {"startHistoryId": mailbox.history_id, "historyTypes": "messageAdded", "maxResults": 100}
    if mailbox.page_token:
        query["pageToken"] = mailbox.page_token
    response = client.request("history", query=query)
    records = response.get("history", [])
    if not isinstance(records, list):
        raise MailProviderError()
    messages = []
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("messagesAdded", []), list):
            raise MailProviderError()
        for added in record.get("messagesAdded", []):
            if not isinstance(added, dict) or not isinstance(added.get("message"), dict):
                raise MailProviderError()
            messages.append(added["message"])
    return response, messages


def full_page(client, mailbox):
    query = {"q": "after:" + str(int(mailbox.activated_at.timestamp()) - 1), "maxResults": 100, "includeSpamTrash": "false"}
    if mailbox.page_token:
        query["pageToken"] = mailbox.page_token
    response = client.request("messages", query=query)
    messages = response.get("messages", [])
    if not isinstance(messages, list):
        raise MailProviderError()
    return response, messages


def fetch_page(client, mailbox):
    try:
        return full_page(client, mailbox) if mailbox.full_sync_history else history_page(client, mailbox)
    except MailProviderError as error:
        if error.status == 400 and mailbox.page_token:
            mailbox.page_token = None
            return fetch_page(client, mailbox)
        if error.status != 404 or mailbox.full_sync_history:
            raise
        mailbox.full_sync_history = history_identifier(client.request("profile").get("historyId"))
        mailbox.page_token = None
        return full_page(client, mailbox)


def sync_mail(payload):
    account = account_payload(payload, {"account"})
    with mail_lock("sync:" + account):
        check_job_lease()
        client = GmailClient()
        if client.email != account:
            raise MailContextUnavailable("Gmail-Auftrag gehört zu einem anderen Postfach")
        mailbox = mailbox_state(client)
        try:
            response, messages = fetch_page(client, mailbox)
            page = response.get("nextPageToken")
            if page is not None and (not isinstance(page, str) or not 1 <= len(page) <= 8192 or page == mailbox.page_token):
                raise MailProviderError()
            next_history = mailbox.full_sync_history or history_identifier(response.get("historyId"))
            for message in messages:
                if not isinstance(message, dict):
                    raise MailProviderError()
                queue_received_mail(account, message.get("id"))
            if not page:
                mailbox.history_id, mailbox.full_sync_history = next_history, None
                mailbox.last_synced_at = datetime.now(UTC)
            mailbox.page_token, mailbox.last_error = page, None
            check_job_lease(lock=True)
            envelope = g.get("job_envelope")
            if envelope:
                database.session.get(Job, envelope["id"]).available_at = datetime.now(UTC) + timedelta(seconds=2 if page else 60)
            database.session.commit()
        except Exception as error:
            database.session.rollback()
            check_job_lease(lock=True)
            mailbox.last_error = type(error).__name__
            database.session.commit()
            raise
