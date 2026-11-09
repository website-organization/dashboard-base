import re

from flask import abort
from sqlalchemy import select

from app.database import database
from app.mock_payment_boundary import mock_payment_allowed
from app.models import AuditLog, BankTransaction, Invoice, Payment, PaymentReview
from app.payment_balance import reconcile_invoice
from app.payment_lock import payment_lock
from app.payment_matching import assign_payment, invoice_problem


def review_payment(payment_id, value, actor_id):
    if value.get("confirmed") is not True or type(value.get("version")) is not int or value["version"] < 1:
        abort(400, "Aktueller Buchungsstand und ausdrückliche Bestätigung erforderlich")
    reason = value.get("reason")
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 1000 or any(ord(c) < 32 and c not in "\r\n\t" for c in reason):
        abort(400, "Eine nachvollziehbare Begründung mit höchstens 1000 Zeichen ist erforderlich")
    reference = value.get("invoice_reference")
    if reference is not None and (not isinstance(reference, str) or not re.fullmatch(r"SW-\d{4}-\d{7,}", reference.upper()) or len(reference) > 40):
        abort(400, "Gültige Rechnungsnummer oder ausdrücklich keine Zuordnung angeben")
    with payment_lock():
        payment = database.session.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
        if payment is None:
            abort(404, "Bankbuchung nicht vorhanden")
        if payment.version != value["version"]:
            abort(409, "Bankbuchung wurde inzwischen geändert; bitte neu laden")
        transaction = database.session.get(BankTransaction, payment.bank_transaction_id)
        if transaction is None or (payment.amount, payment.currency, payment.reference) != (
            transaction.amount,
            transaction.currency,
            transaction.reference,
        ):
            abort(409, "Bankbuchung ist nicht unverändert nachgewiesen")
        invoice = None
        if reference is not None:
            if payment.currency != "EUR" or not payment.amount:
                abort(400, "Nur bestätigte EUR-Buchungen mit einem Betrag können zugeordnet werden")
            invoice = database.session.scalar(select(Invoice).where(Invoice.reference == reference.upper()))
            if invoice_problem(invoice):
                abort(400, "Unveränderte Rechnung zu einem bestätigten Auftrag erforderlich")
        if transaction.account == "MOCK-ACCEPTANCE-LEDGER" or invoice and not mock_payment_allowed(invoice, transaction):
            abort(409, "Die Zuordnung kontrollierter Testzahlungen und Testrechnungen erfolgt ausschließlich im eigenen Gesamttest.")
        previous = payment.invoice_id
        identifier = invoice.id if invoice else None
        changed = assign_payment(payment, identifier, "MANUAL", None if invoice else "MANUALLY_IGNORED")
        if not changed:
            payment.version += 1
        database.session.add(
            PaymentReview(
                payment_id=payment.id,
                previous_invoice_id=previous,
                invoice_id=identifier,
                actor_id=actor_id,
                reason=reason.strip(),
                version=payment.version,
            )
        )
        database.session.add(AuditLog(actor_id=actor_id, action="PAYMENT_MANUALLY_REVIEWED", entity=f"payment:{payment.id}"))
        database.session.flush()
        for invoice_id in sorted({entry for entry in [previous, identifier] if entry is not None}):
            reconcile_invoice(invoice_id, actor_id)
        database.session.commit()
        return payment
