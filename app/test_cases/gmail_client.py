import base64
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from app.gmail_client import GmailClient
from app.mail_errors import MailConfigurationError, MailContextUnavailable, MailProviderError
from app.test_cases.mail_fixtures import own_message, wire


class GmailClientCases(unittest.TestCase):
    def setUp(self):
        boundary = ExitStack()
        self.addCleanup(boundary.close)
        boundary.enter_context(patch("app.gmail_client.gmail_credentials", return_value={"email": "own@example.invalid"}))
        self.refresh = boundary.enter_context(patch("app.gmail_client.refresh_access", return_value="own-inert-access-token"))
        self.request = boundary.enter_context(patch("app.gmail_client.google_request", return_value={"emailAddress": "own@example.invalid"}))
        self.client = GmailClient()
        self.request.reset_mock()
        self.refresh.reset_mock()

    def test_gmail_client_requires_matching_mailbox_identity(self):
        self.assertEqual(self.client.email, "own@example.invalid")
        self.request.return_value = {"emailAddress": "foreign@example.invalid"}
        with self.assertRaises(MailConfigurationError):
            GmailClient()

    def test_gmail_authentication_retries_only_once_and_preserves_other_errors(self):
        self.request.side_effect = [MailProviderError(401), {"own": "result"}]
        self.assertEqual(self.client.request("messages", query={"q": "own query"}), {"own": "result"})
        self.assertEqual((self.request.call_count, self.refresh.call_count), (2, 1))
        self.assertIn("q=own+query", self.request.call_args.args[0])
        for status in [400, 401, 403, 429, 503]:
            self.request.reset_mock()
            self.refresh.reset_mock()
            self.request.side_effect = MailProviderError(status)
            with self.subTest(status=status), self.assertRaises(MailProviderError):
                self.client.request("messages")
            self.assertEqual(self.request.call_count, 2 if status == 401 else 1)
            self.assertEqual(self.refresh.call_count, 1 if status == 401 else 0)
        with self.subTest(refresh="provider error"):
            self.request.reset_mock()
            self.request.side_effect = MailProviderError(401)
            self.refresh.side_effect = MailProviderError(503)
            with self.assertRaises(MailProviderError) as failure:
                self.client.request("messages")
            self.assertEqual(failure.exception.status, 401)
            self.assertEqual(self.request.call_count, 1)

    def test_gmail_raw_content_validates_encoding_and_quotes_provider_identifier(self):
        encoded = base64.urlsafe_b64encode(b"own exact message bytes").decode().rstrip("=")
        self.request.return_value = {"message": {"raw": encoded}}
        self.assertEqual(self.client.draft_content("own/id"), b"own exact message bytes")
        self.assertIn("drafts/own%2Fid?format=raw", self.request.call_args.args[0])
        self.request.return_value = {"raw": encoded}
        self.assertEqual(self.client.message_content("own/message"), b"own exact message bytes")
        for value in [{}, {"raw": None}, {"raw": "%%%"}, {"raw": 1}]:
            self.request.return_value = value
            with self.subTest(value=value), self.assertRaises(MailProviderError):
                self.client.message_content("own")
        for value in [{}, {"message": None}, {"message": {"raw": "%%%"}}]:
            self.request.return_value = value
            with self.subTest(draft=value), self.assertRaises(MailProviderError):
                self.client.draft_content("own")

    def test_gmail_draft_creation_requires_exact_nonempty_provider_id_and_bytes(self):
        self.request.return_value = {"id": "own-draft"}
        self.assertEqual(self.client.create_draft(b"own message"), "own-draft")
        self.assertEqual(base64.urlsafe_b64decode(self.request.call_args.args[1]["message"]["raw"]), b"own message")
        for value in [{}, {"id": None}, {"id": ""}, {"id": 1}]:
            self.request.return_value = value
            with self.subTest(value=value), self.assertRaises(MailProviderError):
                self.client.create_draft(b"own message")
        with self.subTest(endpoint="send"):
            self.request.return_value = {"id": "own-sent"}
            self.assertEqual(self.client.send_draft("own-draft"), {"id": "own-sent"})
            self.assertEqual(self.request.call_args.args[1], {"id": "own-draft"})
        with self.subTest(endpoint="delete"):
            self.client.delete_draft("own/id")
            self.assertTrue(self.request.call_args.args[0].endswith("drafts/own%2Fid"))
            self.assertEqual(self.request.call_args.args[3], "DELETE")

    def test_gmail_outbox_and_legacy_search_require_matching_unique_identity(self):
        marker = "<own-message@example.invalid>"
        headers = {"payload": {"headers": [{"name": "X-Website-Outbox-ID", "value": marker}]}}
        self.request.side_effect = [
            {"messages": [{"id": "own-message"}]},
            headers,
            {"drafts": [{"id": "own-draft"}]},
            {"message": headers},
        ]
        content = wire(own_message())
        with self.subTest(mode="outbox message"):
            self.assertEqual(self.client.sent(marker, content), "own-message")
        with self.subTest(mode="outbox draft"):
            self.assertEqual(self.client.drafts(marker, content), [{"id": "own-draft"}])
        for method in [self.client.sent, self.client.drafts]:
            with self.subTest(mismatched_marker=method.__name__), self.assertRaises(MailContextUnavailable):
                method("<foreign@example.invalid>", content)
        self.request.side_effect = None
        with self.subTest(mode="empty outbox messages"):
            self.request.return_value = {"messages": []}
            self.assertIsNone(self.client.sent(marker, content))
        with self.subTest(mode="empty outbox drafts"):
            self.request.return_value = {"drafts": []}
            self.assertEqual(self.client.drafts(marker, content), [])
        for values, expected in [([], None), ([{"id": "own-legacy"}], "own-legacy"), ([{}, {}], "ERROR"), (None, "ERROR")]:
            self.request.return_value = {"messages": values}
            with self.subTest(legacy_messages=values):
                if expected == "ERROR":
                    with self.assertRaises(MailProviderError):
                        self.client.sent("<legacy@example.invalid>")
                else:
                    self.assertEqual(self.client.sent("<legacy@example.invalid>"), expected)
        for value, valid in [({"drafts": []}, True), ({"drafts": [], "nextPageToken": "next"}, False), ({"drafts": "bad"}, False)]:
            self.request.return_value = value
            with self.subTest(legacy_drafts=value):
                if valid:
                    self.assertEqual(self.client.drafts("<legacy@example.invalid>"), [])
                else:
                    with self.assertRaises(MailProviderError):
                        self.client.drafts("<legacy@example.invalid>")
