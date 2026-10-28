from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.bank_client import AqBankingClient
from app.bank_configuration import banking_configuration
from app.bank_errors import BankConfigurationError, BankSnapshotConflict
from app.bank_statements import bank_statements
from app.bank_store import bank_account, bank_lock, record_snapshot
from app.build_progress import check_job_lease
from app.database import database
from app.models import BankAccount


def sync_bank(payload):
    configuration = banking_configuration()
    if not isinstance(payload, dict) or set(payload) != {"account"} or payload["account"] != configuration["iban"]:
        raise BankConfigurationError("Bankauftrag gehört nicht zum konfigurierten Konto")
    with bank_lock(configuration["iban"]):
        check_job_lease()
        today = datetime.now(ZoneInfo("Europe/Berlin")).date()
        earliest = today - timedelta(days=89)
        existing = database.session.get(BankAccount, configuration["iban"])
        if existing is None and configuration["first_date"] < earliest:
            raise BankConfigurationError("Erstabruf benötigt einen Beginn innerhalb der letzten 90 Tage")
        account = bank_account(configuration)
        try:
            first_date = max(account.first_date, earliest)
            if account.checked_through and account.checked_through < first_date - timedelta(days=1):
                raise BankSnapshotConflict("Bankabruf enthält eine historische Lücke; manuelle Prüfung erforderlich")
            client = AqBankingClient(configuration)
            content = client.statements(first_date, today)
            rows = bank_statements(content, account.iban, first_date, today)
            check_job_lease()
            record_snapshot(configuration, rows, first_date, today)
        except Exception as error:
            database.session.rollback()
            check_job_lease(lock=True)
            account.last_error = type(error).__name__
            database.session.commit()
            raise
