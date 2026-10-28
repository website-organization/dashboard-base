import hashlib
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from flask import g
from sqlalchemy import select, text

from app.bank_errors import BankAlreadyRunning, BankConfigurationError, BankSnapshotConflict
from app.bank_identity import statement_signature
from app.build_progress import check_job_lease
from app.database import database
from app.models import BankAccount, BankTransaction, Job, JobLog
from app.queue import enqueue


@contextmanager
def bank_lock(account):
    identifier = int.from_bytes(hashlib.sha256(account.encode()).digest()[:4], "big") & 0x7FFFFFFF
    with database.engine.connect() as connection:
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(805123, :identifier)"), {"identifier": identifier})
        connection.commit()
        if not acquired:
            raise BankAlreadyRunning("Bankkonto wird bereits abgerufen")
        try:
            yield
        finally:
            try:
                connection.execute(text("SELECT pg_advisory_unlock(805123, :identifier)"), {"identifier": identifier})
                connection.commit()
            except Exception:
                connection.invalidate()
                raise


def bank_account(configuration):
    account = database.session.get(BankAccount, configuration["iban"])
    if account is None:
        account = BankAccount(iban=configuration["iban"], first_date=configuration["first_date"])
        database.session.add(account)
        check_job_lease(lock=True)
        database.session.commit()
    if account.first_date != configuration["first_date"]:
        raise BankConfigurationError("Beginn des gespeicherten Bankabrufs darf nicht stillschweigend geändert werden")
    return account


def record_snapshot(configuration, rows, first_date, last_date):
    check_job_lease(lock=True)
    account = database.session.scalar(select(BankAccount).where(BankAccount.iban == configuration["iban"]).with_for_update())
    existing = database.session.scalars(
        select(BankTransaction).where(
            BankTransaction.account == account.iban, BankTransaction.booking_date >= first_date, BankTransaction.booking_date <= last_date
        )
    ).all()
    recorded = Counter(entry.signature for entry in existing)
    records = {(entry.signature, entry.occurrence): entry for entry in existing}
    signatures = [statement_signature(row) for row in rows]
    incoming = Counter(signatures)
    if any(incoming[signature] < count for signature, count in recorded.items()):
        raise BankSnapshotConflict("Bankbestand widerspricht bereits importierten Buchungen; manuelle Prüfung erforderlich")
    occurrences = Counter()
    imported = 0
    identifiers = []
    for row, signature in zip(rows, signatures, strict=True):
        occurrences[signature] += 1
        occurrence = occurrences[signature]
        if occurrence <= recorded[signature]:
            previous = records[signature, occurrence]
            source = row["details"].get("source")
            if source and source != previous.details.get("source"):
                previous.details = {**previous.details, "source": source}
            continue
        identifier = hashlib.sha256(f"{account.iban}\0{signature}\0{occurrence}".encode()).hexdigest()
        database.session.add(
            BankTransaction(
                id=identifier,
                account=account.iban,
                signature=signature,
                occurrence=occurrence,
                booking_date=date.fromisoformat(row["booking_date"]),
                value_date=date.fromisoformat(row["value_date"]) if row["value_date"] else None,
                amount=Decimal(row["amount"]),
                currency=row["currency"],
                reference=row["reference"],
                details=row["details"],
            )
        )
        imported += 1
        identifiers.append(identifier)
    if identifiers:
        key = hashlib.sha256("\0".join(sorted(identifiers)).encode()).hexdigest()
        enqueue("PAYMENT_MATCH", "bank-payments:" + key, {})
    account.checked_through, account.last_synced_at, account.last_error = last_date, datetime.now(UTC), None
    envelope = g.get("job_envelope")
    if envelope:
        database.session.get(Job, envelope["id"]).available_at = datetime.now(UTC) + timedelta(seconds=configuration["interval_seconds"])
        database.session.add(JobLog(job_id=envelope["id"], event=f"BANK_SYNC:IMPORTED:{imported}"))
    database.session.commit()
    return imported
