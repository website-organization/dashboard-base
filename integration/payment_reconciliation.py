from decimal import Decimal

from sqlalchemy import text

from app.database import database
from app.models import CustomerSubscription, Domain, Invoice, Job, Payment, PaymentReview
from app.payment_coverage import domain_payment
from app.payment_lock import PaymentBusy
from app.payment_matching import imported_payment
from app.payment_reconciliation import match_payments
from integration.fixtures import actors
from integration.payment_fixtures import booked_transaction, confirmed_invoice
from integration.support import IntegrationCase


class ActualPaymentReconciliationCases(IntegrationCase):
    def test_partial_full_excess_and_refund_change_real_invoice_balance(self):
        customer, _, invoice = confirmed_invoice()
        document, snapshot = invoice.document, dict(invoice.snapshot)
        for identifier, amount, expected, balance in [
            (1, "50.00", "PARTIAL", "50.00"),
            (2, "100.00", "PAID", "150.00"),
            (3, "25.00", "PAID", "175.00"),
            (4, "-25.00", "PAID", "150.00"),
        ]:
            with self.subTest(amount=amount):
                booked_transaction(identifier, amount, day=identifier + 1)
                match_payments({})
                database.session.refresh(invoice)
                self.assertEqual((invoice.status, invoice.received_amount), (expected, Decimal(balance)))
                self.assertEqual(domain_payment(customer), expected == "PAID")
                self.assertEqual((invoice.document, invoice.snapshot), (document, snapshot))
        refund = database.session.query(Payment).filter_by(amount=Decimal("-25.00")).one()
        original = database.session.query(Payment).filter_by(amount=Decimal("25.00")).one()
        self.assertEqual(refund.reverses_id, original.id)
        subscription = database.session.get(CustomerSubscription, customer.id)
        self.assertIsNotNone(subscription)
        subscription_state = (subscription.started_at, subscription.paid_until)
        customer.live = True
        domain = Domain(customer_id=customer.id, hostname="own-integration.example.org", dns_ready=True, tls_ready=True)
        database.session.add(domain)
        database.session.commit()
        booked_transaction(5, "-100.00", day=6)
        match_payments({})
        database.session.refresh(invoice)
        self.assertEqual((invoice.status, invoice.received_amount), ("PARTIAL", Decimal("50.00")))
        self.assertFalse(customer.live)
        self.assertFalse(domain.tls_ready)
        self.assertFalse(domain.publish_request["intent"]["enabled"])
        self.assertEqual(domain.publish_state, "WAITING_PAYMENT")
        self.assertEqual(database.session.query(Job).filter_by(kind="PUBLISH").count(), 1)
        self.assertEqual((subscription.started_at, subscription.paid_until), subscription_state)
        payment_state = [(row.id, row.version, row.invoice_id) for row in database.session.query(Payment).order_by(Payment.id)]
        match_payments({})
        self.assertEqual([(row.id, row.version, row.invoice_id) for row in database.session.query(Payment).order_by(Payment.id)], payment_state)

    def test_actual_manual_review_rejects_stale_version_and_automatic_rematching(self):
        admin, _ = actors()
        _, _, invoice = confirmed_invoice()
        transaction = booked_transaction(1)
        payment = imported_payment(transaction)
        database.session.commit()
        login = self.client.post("/api/login", json={"username": admin.username, "password": "Own-Integration-Password!"})
        headers = {"X-CSRF-Token": login.json["csrf_token"]}
        body = {"confirmed": True, "version": payment.version, "invoice_reference": None, "reason": "Own isolated review"}
        route = f"/api/payments/{payment.id}/assignment"
        response = self.client.post(route, headers=headers, json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "IGNORED")
        self.assertEqual(self.client.post(route, headers=headers, json=body).status_code, 409)
        self.assertEqual(database.session.query(PaymentReview).count(), 1)
        match_payments({})
        database.session.refresh(payment)
        self.assertEqual((payment.assignment_source, payment.invoice_id, payment.status), ("MANUAL", None, "IGNORED"))
        body.update(version=payment.version, invoice_reference=invoice.reference)
        response = self.client.post(route, headers=headers, json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["invoice_status"], "PAID")
        self.assertEqual(database.session.query(PaymentReview).count(), 2)
        self.assertEqual(database.session.get(Invoice, invoice.id).document, b"own immutable invoice bytes")

    def test_actual_second_database_connection_cannot_enter_payment_critical_section(self):
        _, _, invoice = confirmed_invoice()
        booked_transaction(1)
        with database.engine.connect() as competing:
            self.assertTrue(competing.scalar(text("SELECT pg_try_advisory_lock(805124, 1)")))
            competing.commit()
            try:
                with self.assertRaises(PaymentBusy):
                    match_payments({})
                self.assertEqual(database.session.query(Payment).count(), 0)
                self.assertEqual(invoice.status, "OPEN")
            finally:
                self.assertTrue(competing.scalar(text("SELECT pg_advisory_unlock(805124, 1)")))
                competing.commit()
        match_payments({})
        database.session.refresh(invoice)
        self.assertEqual((invoice.status, invoice.received_amount), ("PAID", Decimal("150.00")))
        self.assertEqual(database.session.query(Payment).count(), 1)

    def test_full_refund_removes_coverage_and_links_original_payment(self):
        customer, _, invoice = confirmed_invoice()
        booked_transaction(1)
        match_payments({})
        self.assertTrue(domain_payment(customer))
        booked_transaction(2, "-150.00", day=3)
        match_payments({})
        database.session.refresh(invoice)
        self.assertEqual((invoice.status, invoice.received_amount), ("REVERSED", Decimal("0.00")))
        self.assertFalse(domain_payment(customer))
        original = database.session.query(Payment).filter_by(amount=Decimal("150.00")).one()
        refund = database.session.query(Payment).filter_by(amount=Decimal("-150.00")).one()
        self.assertEqual((refund.status, refund.reverses_id), ("REFUND", original.id))
        self.assertEqual(database.session.query(CustomerSubscription).count(), 1)

    def test_invalid_manual_review_does_not_modify_payment_or_invoice(self):
        admin, _ = actors()
        _, _, invoice = confirmed_invoice()
        payment = imported_payment(booked_transaction(1))
        database.session.commit()
        login = self.client.post("/api/login", json={"username": admin.username, "password": "Own-Integration-Password!"})
        headers = {"X-CSRF-Token": login.json["csrf_token"]}
        body = {"confirmed": True, "version": payment.version, "invoice_reference": invoice.reference, "reason": "Own isolated review"}
        for changes in [
            {"confirmed": False},
            {"confirmed": 1},
            {"version": True},
            {"version": 0},
            {"version": "1"},
            {"reason": ""},
            {"reason": " "},
            {"reason": "x" * 1001},
            {"reason": "bad\x00reason"},
            {"invoice_reference": 1},
            {"invoice_reference": "invalid"},
            {"invoice_reference": "SW-2026-9999999"},
        ]:
            with self.subTest(changes=changes):
                response = self.client.post(f"/api/payments/{payment.id}/assignment", headers=headers, json={**body, **changes})
                self.assertEqual(response.status_code, 400)
                database.session.refresh(payment)
                database.session.refresh(invoice)
                self.assertEqual((payment.status, payment.invoice_id, payment.version), ("UNMATCHED", None, 1))
                self.assertEqual((invoice.status, invoice.received_amount), ("OPEN", Decimal("0.00")))
                self.assertEqual(database.session.query(PaymentReview).count(), 0)
