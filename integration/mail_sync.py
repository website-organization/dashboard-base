from app.database import database
from app.mail_errors import MailProviderError
from app.mail_sync import sync_mail
from app.models import Job, MailReceipt
from integration.mail_inbox_fixtures import ControlledInboxCase


class ActualMailboxSyncCases(ControlledInboxCase):
    def test_incremental_history_queues_each_message_once_and_advances_only_committed_pointer(self):
        response = {"historyId": "2", "history": [{"messagesAdded": [{"message": {"id": "own-message"}}, {"message": {"id": "own-message"}}]}]}
        self.provider.request.return_value = response
        sync_mail({"account": self.account})
        sync_mail({"account": self.account})
        self.assertEqual(self.mailbox.history_id, "2")
        self.assertIsNotNone(self.mailbox.last_synced_at)
        jobs = database.session.query(Job).filter_by(kind="MAIL_RECEIVE").all()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].payload, {"account": self.account, "message_id": "own-message"})
        self.assertEqual(database.session.query(MailReceipt).count(), 0)

    def test_expired_history_falls_back_to_bounded_full_sync_with_correct_pointer(self):
        self.provider.request.side_effect = [MailProviderError(404), {"historyId": "200"}, {"messages": [{"id": "own-message"}]}]
        sync_mail({"account": self.account})
        self.assertEqual(self.mailbox.history_id, "200")
        self.assertIsNone(self.mailbox.full_sync_history)
        self.assertIsNone(self.mailbox.page_token)
        self.assertEqual([call.args[0] for call in self.provider.request.call_args_list], ["history", "profile", "messages"])
        self.assertTrue(self.provider.request.call_args.kwargs["query"]["q"].startswith("after:"))
        self.assertEqual(database.session.query(Job).filter_by(kind="MAIL_RECEIVE").count(), 1)

    def test_invalid_late_message_rolls_back_entire_page_and_repeated_page_is_not_success(self):
        self.provider.request.return_value = {
            "historyId": "2",
            "history": [{"messagesAdded": [{"message": {"id": "own-good"}}, {"message": {"id": ""}}]}],
        }
        with self.assertRaises(MailProviderError):
            sync_mail({"account": self.account})
        self.assertEqual(self.mailbox.history_id, "1")
        self.assertEqual(self.mailbox.last_error, "MailProviderError")
        self.assertEqual(database.session.query(Job).filter_by(kind="MAIL_RECEIVE").count(), 0)
        self.mailbox.page_token = "own-page"
        database.session.commit()
        self.provider.request.return_value = {"historyId": "2", "nextPageToken": "own-page"}
        with self.assertRaises(MailProviderError):
            sync_mail({"account": self.account})
        self.assertEqual(self.mailbox.page_token, "own-page")
        self.assertEqual(self.mailbox.history_id, "1")
        self.assertEqual(database.session.query(Job).filter_by(kind="MAIL_RECEIVE").count(), 0)
