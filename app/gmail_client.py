import base64
from urllib.parse import quote, urlencode

from app.gmail_credentials import gmail_credentials
from app.gmail_http import google_request, refresh_access
from app.gmail_outbox import find_outbox
from app.mail_errors import MailConfigurationError, MailContextUnavailable, MailProviderError
from app.mail_message import outbox_marker


class GmailClient:
    def __init__(self):
        self.credentials = gmail_credentials()
        self.email = self.credentials["email"]
        self.token = refresh_access(self.credentials)
        if self.request("profile").get("emailAddress") != self.email:
            raise MailConfigurationError("Gmail-Zugang gehört zu einem anderen Postfach")

    def request(self, path, data=None, query=None, method=None):
        address = "https://gmail.googleapis.com/gmail/v1/users/me/" + path
        if query:
            address += "?" + urlencode(query)
        try:
            return google_request(address, data, self.token, method)
        except MailProviderError as error:
            if error.status != 401:
                raise
            try:
                self.token = refresh_access(self.credentials)
            except MailProviderError:
                raise MailProviderError(401) from None
            return google_request(address, data, self.token, method)

    def sent(self, message_id, content=None):
        if content is not None and outbox_marker(content):
            if outbox_marker(content) != message_id:
                raise MailContextUnavailable("Gespeicherte Outbox-Kennung widerspricht der Nachricht")
            messages = find_outbox(self, "messages", content)
            return messages[0]["id"] if messages else None
        result = self.request("messages", query={"q": "in:sent rfc822msgid:" + message_id, "maxResults": 2, "includeSpamTrash": "true"})
        messages = result.get("messages", [])
        if not isinstance(messages, list) or len(messages) > 1:
            raise MailProviderError()
        return messages[0]["id"] if messages else None

    def drafts(self, message_id, content=None):
        if content is not None and outbox_marker(content):
            if outbox_marker(content) != message_id:
                raise MailContextUnavailable("Gespeicherte Outbox-Kennung widerspricht der Nachricht")
            return find_outbox(self, "drafts", content)
        result = self.request("drafts", query={"q": "rfc822msgid:" + message_id, "maxResults": 100})
        if result.get("nextPageToken") or not isinstance(result.get("drafts", []), list):
            raise MailProviderError()
        return result.get("drafts", [])

    def create_draft(self, content):
        result = self.request("drafts", {"message": {"raw": base64.urlsafe_b64encode(content).decode()}})
        if not isinstance(result.get("id"), str) or not result["id"]:
            raise MailProviderError()
        return result["id"]

    def draft_content(self, draft_id):
        result = self.request("drafts/" + quote(draft_id, safe=""), query={"format": "raw"})
        try:
            encoded = result["message"]["raw"]
            return base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
        except (KeyError, ValueError, TypeError):
            raise MailProviderError() from None

    def send_draft(self, draft_id):
        return self.request("drafts/send", {"id": draft_id})

    def delete_draft(self, draft_id):
        return self.request("drafts/" + quote(draft_id, safe=""), method="DELETE")

    def message_content(self, message_id):
        result = self.request("messages/" + quote(message_id, safe=""), query={"format": "raw"})
        try:
            encoded = result["raw"]
            return base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
        except (KeyError, ValueError, TypeError):
            raise MailProviderError() from None
