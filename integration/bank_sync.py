from datetime import date, timedelta

from app.bank_errors import BankConfigurationError, BankDataError, BankProviderError, BankSnapshotConflict
from app.bank_sync import sync_bank
from app.build_progress import JobLeaseLost
from app.database import database
from app.models import BankAccount, BankTransaction, Job, JobLog
from integration.bank_sync_fixtures import BankSyncCase


class ActualBankSyncCases(BankSyncCase):
    def test_actual_bank_sync_imports_owned_xml_once_and_preserves_original_transaction(self):
        sync_bank(self.payload)
        row = database.session.query(BankTransaction).one()
        original = (row.id, row.amount, row.reference, row.details)
        self.assertEqual(str(row.amount), "0.50")
        account = database.session.get(BankAccount, self.payload["account"])
        self.assertEqual((account.checked_through, account.last_error), (self.today, None))
        self.assertEqual(self.provider.statements.call_args.args, (date.fromisoformat(self.configuration["first_date"]), self.today))
        available = database.session.get(Job, self.job_id).available_at
        self.assertEqual(available, self.now + timedelta(seconds=300))
        self.assertEqual(account.last_synced_at, self.now)
        sync_bank(self.payload)
        row = database.session.query(BankTransaction).one()
        self.assertEqual((row.id, row.amount, row.reference, row.details), original)
        self.assertEqual(database.session.query(Job).filter_by(kind="PAYMENT_MATCH").count(), 1)
        self.assertEqual(database.session.query(JobLog).filter_by(job_id=self.job_id, event="BANK_SYNC:IMPORTED:0").count(), 1)

    def test_actual_bank_sync_rejects_foreign_payload_or_lost_worker_before_provider_access(self):
        for payload in [None, [], {}, {"account": "FOREIGN"}, {**self.payload, "extra": True}]:
            with self.subTest(payload=payload), self.assertRaises(BankConfigurationError):
                sync_bank(payload)
        job = database.session.get(Job, self.job_id)
        job.lease_token = "f" * 32
        database.session.commit()
        with self.assertRaises(JobLeaseLost):
            sync_bank(self.payload)
        self.factory.assert_not_called()
        self.assertEqual(database.session.query(BankAccount).count(), 0)

    def test_actual_bank_sync_first_window_boundary_and_existing_history_gap_are_distinct(self):
        self.configuration["first_date"] = (self.today - timedelta(days=90)).isoformat()
        self.save_configuration()
        with self.assertRaises(BankConfigurationError):
            sync_bank(self.payload)
        self.factory.assert_not_called()
        account = BankAccount(iban=self.payload["account"], first_date=self.today - timedelta(days=90))
        database.session.add(account)
        database.session.commit()
        earliest = self.today - timedelta(days=89)
        account.checked_through = earliest - timedelta(days=2)
        database.session.commit()
        with self.assertRaises(BankSnapshotConflict):
            sync_bank(self.payload)
        self.assertEqual(account.last_error, "BankSnapshotConflict")
        self.factory.assert_not_called()
        account.checked_through = earliest - timedelta(days=1)
        database.session.commit()
        sync_bank(self.payload)
        self.assertEqual(self.provider.statements.call_args.args, (earliest, self.today))
        self.assertIsNone(account.last_error)

    def test_actual_bank_sync_provider_or_invalid_xml_retains_snapshot_and_records_only_error_type(self):
        sync_bank(self.payload)
        account = database.session.get(BankAccount, self.payload["account"])
        synced = account.last_synced_at
        original = [(row.id, row.details) for row in database.session.query(BankTransaction)]
        self.provider.statements.side_effect = BankProviderError("own private diagnostic")
        with self.assertRaises(BankProviderError):
            sync_bank(self.payload)
        self.assertEqual(account.last_error, "BankProviderError")
        self.assertEqual(account.last_synced_at, synced)
        self.provider.statements.side_effect = None
        self.provider.statements.return_value = b"not xml"
        with self.assertRaises(BankDataError):
            sync_bank(self.payload)
        self.assertEqual(account.last_error, "BankDataError")
        self.assertEqual([(row.id, row.details) for row in database.session.query(BankTransaction)], original)

    def test_actual_bank_sync_lost_lease_during_provider_call_cannot_write_success_or_error(self):
        def lose_lease(first, last):
            job = database.session.get(Job, self.job_id)
            job.lease_token = "f" * 32
            database.session.commit()
            return self.statement(first, last)

        self.provider.statements.side_effect = lose_lease
        with self.assertRaises(JobLeaseLost):
            sync_bank(self.payload)
        database.session.rollback()
        account = database.session.get(BankAccount, self.payload["account"])
        self.assertIsNone(account.last_synced_at)
        self.assertIsNone(account.last_error)
        self.assertEqual(database.session.query(BankTransaction).count(), 0)
        self.assertEqual(database.session.query(Job).filter_by(kind="PAYMENT_MATCH").count(), 0)
