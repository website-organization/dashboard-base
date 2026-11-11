import unittest
from unittest.mock import Mock, patch

from app.gmail_outbox import find_outbox, outbox_query
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.test_cases.mail_fixtures import own_message, wire


def metadata(marker):
    return {"payload": {"headers": [{"name": "X-Website-Outbox-ID", "value": marker}]}}


class MailOutboxCases(unittest.TestCase):
    def test_outbox_pagination_ignores_foreign_messages_and_repeated_provider_ids(self):
        content = wire(own_message())
        marker = "<own-message@example.invalid>"
        client = Mock()
        client.request.side_effect = [
            {"messages": [{"id": "foreign/id"}, {"id": "own/id"}], "nextPageToken": "next"},
            metadata("<foreign@example.invalid>"),
            metadata(marker),
            {"messages": [{"id": "own/id"}]},
        ]
        self.assertEqual(find_outbox(client, "messages", content), [{"id": "own/id"}])
        self.assertEqual(client.request.call_count, 4)
        self.assertEqual(client.request.call_args_list[1].args[0], "messages/foreign%2Fid")
        self.assertEqual(client.request.call_args_list[2].args[0], "messages/own%2Fid")
        self.assertEqual(client.request.call_args.kwargs["query"]["pageToken"], "next")
        self.assertEqual(client.request.call_args.kwargs["query"]["includeSpamTrash"], "true")

    def test_outbox_duplicate_markers_and_multiple_messages_are_uncertain(self):
        content = wire(own_message())
        marker = "<own-message@example.invalid>"
        for replies in [
            [{"messages": [{"id": "own-1"}, {"id": "own-2"}]}, metadata(marker), metadata(marker)],
            [{"messages": [{"id": "own-1"}]}, {"payload": {"headers": metadata(marker)["payload"]["headers"] * 2}}],
        ]:
            with self.subTest(responses=len(replies)):
                client = Mock()
                client.request.side_effect = replies
                with self.assertRaises(MailDeliveryUncertain):
                    find_outbox(client, "messages", content)

    def test_outbox_malformed_pages_and_bounded_search_never_become_empty_success(self):
        content = wire(own_message())
        for replies in [
            [{"messages": None}],
            [{"messages": ["not-an-entry"]}],
            [{"messages": [{"id": ""}]}],
            [{"messages": [{"id": "x" * 161}]}],
            [{"messages": [{"id": "own"}]}, {"payload": {"headers": None}}],
            [{"messages": [{"id": "own"}]}, {"payload": {"headers": [{"name": 1, "value": "own"}]}}],
            [{"nextPageToken": "same"}, {"nextPageToken": "same"}],
            [{"nextPageToken": ""}],
            [{"nextPageToken": True}],
            [{"nextPageToken": "own-" + str(index)} for index in range(5)],
        ]:
            with self.subTest(replies=replies):
                client = Mock()
                client.request.side_effect = replies
                with self.assertRaises(MailProviderError):
                    find_outbox(client, "messages", content)
                self.assertLessEqual(client.request.call_count, 5)
        client = Mock()
        with patch("app.gmail_outbox.time.monotonic", side_effect=[0, 91]), self.assertRaises(MailProviderError):
            find_outbox(client, "messages", content)
        client.request.assert_not_called()

    def test_outbox_draft_metadata_and_date_resource_requirements(self):
        content = wire(own_message())
        client = Mock()
        client.request.side_effect = [{"drafts": [{"id": "own-draft"}]}, {"message": metadata("<own-message@example.invalid>")}]
        self.assertEqual(find_outbox(client, "drafts", content), [{"id": "own-draft"}])
        self.assertTrue(outbox_query(content, "drafts").startswith("in:drafts after:"))
        self.assertTrue(outbox_query(content, "messages").startswith("in:sent after:"))
        for value in [b"Subject: own\r\n\r\n", b"Date: wrong\r\n\r\n", b"Date: Thu, 1 Jan 2026 00:00:00\r\n\r\n"]:
            with self.subTest(date=value), self.assertRaises(MailContextUnavailable):
                outbox_query(value, "messages")
        with self.assertRaises(MailContextUnavailable):
            find_outbox(Mock(), "foreign", content)
