from email import policy
from email.parser import BytesParser

from app.mail_errors import MailProviderError


class ControlledGmailProvider:
    def __init__(self):
        self.email = "own-sender@example.invalid"
        self.draft_rows = {}
        self.sent_rows = {}
        self.created = []
        self.sent_attempts = []
        self.deleted = []

    def sent(self, message_id, content=None):
        matches = [identifier for identifier, raw in self.sent_rows.items() if self.marker(raw) == message_id]
        return matches[0] if matches else None

    def drafts(self, message_id, content=None):
        return [{"id": identifier} for identifier, raw in self.draft_rows.items() if self.marker(raw) == message_id]

    def create_draft(self, content):
        identifier = "own-draft-" + str(len(self.created) + 1)
        self.created.append(identifier)
        self.draft_rows[identifier] = content
        return identifier

    def draft_content(self, identifier):
        if identifier not in self.draft_rows:
            raise MailProviderError(404)
        return self.draft_rows[identifier]

    def send_draft(self, identifier):
        content = self.draft_content(identifier)
        self.sent_attempts.append(identifier)
        message_id = "own-provider-message-" + str(len(self.sent_rows) + 1)
        self.sent_rows[message_id] = content
        del self.draft_rows[identifier]
        return {"id": message_id}

    def delete_draft(self, identifier):
        if identifier not in self.draft_rows:
            raise MailProviderError(404)
        self.deleted.append(identifier)
        del self.draft_rows[identifier]

    def message_content(self, identifier):
        return self.sent_rows[identifier]

    def marker(self, raw):
        return str(BytesParser(policy=policy.default).parsebytes(raw)["X-Website-Outbox-ID"])
