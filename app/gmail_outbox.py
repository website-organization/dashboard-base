import time
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from urllib.parse import quote

from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.mail_message import outbox_marker


def outbox_query(content, resource):
    try:
        message = BytesParser(policy=policy.default).parsebytes(content)
        dates = message.get_all("Date", [])
        if len(dates) != 1:
            raise ValueError()
        created = parsedate_to_datetime(str(dates[0]))
        if created.tzinfo is None:
            raise ValueError()
        return ("in:drafts" if resource == "drafts" else "in:sent") + " after:" + str(max(0, int(created.timestamp()) - 600))
    except (TypeError, ValueError, OverflowError):
        raise MailContextUnavailable("Eindeutiger Nachrichtenzeitpunkt fehlt") from None


def find_outbox(client, resource, content):
    marker = outbox_marker(content)
    if marker is None or resource not in {"drafts", "messages"}:
        raise MailContextUnavailable("Stabile Outbox-Kennung erforderlich")
    query = {"q": outbox_query(content, resource), "maxResults": 100}
    if resource == "messages":
        query["includeSpamTrash"] = "true"
    found, seen, pages = [], set(), set()
    deadline = time.monotonic() + 90
    for _ in range(5):
        if time.monotonic() >= deadline:
            raise MailProviderError()
        response = client.request(resource, query=query)
        entries = response.get(resource, [])
        if not isinstance(entries, list):
            raise MailProviderError()
        for entry in entries:
            identifier = entry.get("id") if isinstance(entry, dict) else None
            if not isinstance(identifier, str) or not identifier or len(identifier) > 160:
                raise MailProviderError()
            if identifier in seen:
                continue
            seen.add(identifier)
            if time.monotonic() >= deadline:
                raise MailProviderError()
            record = client.request(resource + "/" + quote(identifier, safe=""), query={"format": "metadata"})
            message = record.get("message") if resource == "drafts" else record
            payload = message.get("payload") if isinstance(message, dict) else None
            headers = payload.get("headers") if isinstance(payload, dict) else None
            if not isinstance(headers, list):
                raise MailProviderError()
            values = []
            for header in headers:
                if not isinstance(header, dict) or not isinstance(header.get("name"), str) or not isinstance(header.get("value"), str):
                    raise MailProviderError()
                if header["name"].lower() == "x-website-outbox-id":
                    values.append(header["value"].strip())
            if marker in values:
                if len(values) != 1:
                    raise MailDeliveryUncertain("Gmail-Nachrichtenkennung ist mehrdeutig")
                found.append({"id": identifier})
                if len(found) > 1:
                    raise MailDeliveryUncertain("Mehrere Gmail-Nachrichten besitzen dieselbe Outbox-Kennung")
        page = response.get("nextPageToken")
        if page is None:
            return found
        if not isinstance(page, str) or not 1 <= len(page) <= 8192 or page in pages:
            raise MailProviderError()
        pages.add(page)
        query["pageToken"] = page
    raise MailProviderError()
