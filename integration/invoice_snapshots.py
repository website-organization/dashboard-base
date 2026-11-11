import hashlib
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
from threading import Barrier

from app.billing_profile import BillingConfigurationError
from app.database import database
from app.invoice_creation import create_invoice
from app.models import AuditLog, CustomerOrder, Invoice, Job
from integration.order_fixtures import invoice_text, order_fixture, submit_order
from integration.support import IntegrationCase


class ActualInvoiceSnapshotCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = order_fixture(self)
        self.assertEqual(submit_order(self, self.selected).status_code, 303)
        self.order = database.session.query(CustomerOrder).one()

    def test_actual_pdf_and_download_match_confirmed_buyer_prices_terms_and_digest(self):
        create_invoice({"order_id": self.order.id})
        invoice = database.session.query(Invoice).one()
        self.assertEqual(invoice.amount, Decimal("178.50"))
        self.assertTrue(invoice.document.startswith(b"%PDF-"))
        self.assertEqual(hashlib.sha256(invoice.document).hexdigest(), invoice.document_sha256)
        self.assertEqual(invoice.snapshot["buyer"], self.order.billing)
        self.assertEqual(invoice.snapshot["terms_text"], self.order.terms_text)
        self.assertEqual(invoice.snapshot["terms_version"], self.order.terms_version)
        self.assertEqual(
            (invoice.snapshot["net_amount"], invoice.snapshot["tax_amount"], invoice.snapshot["gross_amount"]), ("150.00", "28.50", "178.50")
        )
        content = invoice_text(invoice.document)
        for value in [invoice.reference, "Own Testbetrieb", "Own agreed website scope", "178,50 EUR", "OWN-TEST-ACCOUNT", "OWN-TEST-TAX"]:
            with self.subTest(content=value):
                self.assertIn(value, content)
        response = self.client.get(self.selected.route + "/invoice.pdf")
        self.assertEqual((response.status_code, response.mimetype, response.data), (200, "application/pdf", invoice.document))
        self.assertIn(invoice.reference + ".pdf", response.headers["Content-Disposition"])
        self.assertEqual(database.session.query(Job).filter_by(deduplication_key=f"invoice-mail:{invoice.id}").count(), 1)

    def test_current_tax_changes_before_issue_do_not_change_confirmed_price_or_tax(self):
        selected = self.selected
        response = selected.preview.admin_client.put(
            "/api/billing-settings",
            json={**selected.billing.profile, "version": 1, "tax_rate": "7.00"},
            headers={"X-CSRF-Token": selected.preview.admin_csrf},
        )
        self.assertEqual(response.status_code, 200)
        create_invoice({"order_id": self.order.id})
        invoice = database.session.query(Invoice).one()
        self.assertEqual(invoice.amount, Decimal("178.50"))
        self.assertEqual((invoice.snapshot["tax_rate"], invoice.snapshot["tax_amount"], invoice.snapshot["net_amount"]), ("19.00", "28.50", "150.00"))
        self.assertEqual(invoice.snapshot["seller"]["tax_rate"], "19.00")
        self.assertEqual(self.order.terms_version, "offer-1-1")

    def test_repeated_creation_after_settings_change_preserves_all_invoice_bytes_and_snapshot(self):
        create_invoice({"order_id": self.order.id})
        invoice = database.session.query(Invoice).one()
        original = (invoice.id, invoice.reference, invoice.document, invoice.document_sha256, deepcopy(invoice.snapshot))
        self.selected.billing.profile = {**self.selected.billing.profile, "company_name": "Own changed seller", "iban": "OWN-CHANGED-ACCOUNT"}
        self.selected.billing.version += 1
        self.selected.offer.setup_amount = Decimal("900.00")
        self.selected.offer.version += 1
        database.session.commit()
        create_invoice({"order_id": self.order.id})
        database.session.refresh(invoice)
        self.assertEqual((invoice.id, invoice.reference, invoice.document, invoice.document_sha256, invoice.snapshot), original)
        self.assertEqual(database.session.query(Invoice).count(), 1)
        self.assertEqual(database.session.query(Job).filter_by(kind="MAIL", deduplication_key=f"invoice-mail:{invoice.id}").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="INVOICE_CREATED").count(), 1)
        self.assertEqual(self.client.get(self.selected.route + "/invoice.pdf").data, original[2])

    def test_corrupt_invoice_fails_creation_and_download_without_replacement(self):
        create_invoice({"order_id": self.order.id})
        invoice = database.session.query(Invoice).one()
        digest = invoice.document_sha256
        invoice.document = b"Own corrupt replacement must not be accepted"
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "inkonsistent"):
            create_invoice({"order_id": self.order.id})
        database.session.rollback()
        self.assertEqual(self.client.get(self.selected.route + "/invoice.pdf").status_code, 503)
        self.assertEqual(invoice.document_sha256, digest)
        self.assertEqual(invoice.document, b"Own corrupt replacement must not be accepted")
        self.assertEqual(database.session.query(AuditLog).filter_by(action="INVOICE_CREATED").count(), 1)

    def test_two_actual_parallel_invoice_workers_create_one_document_and_mail_job(self):
        order_id = self.order.id
        database.session.rollback()
        barrier = Barrier(2)

        def generate(_):
            with self.application.app_context():
                barrier.wait(timeout=10)
                create_invoice({"order_id": order_id})
                return database.session.query(Invoice).one().document_sha256

        with ThreadPoolExecutor(max_workers=2) as executor:
            digests = list(executor.map(generate, range(2)))
        self.assertEqual(digests[0], digests[1])
        self.assertEqual(database.session.query(Invoice).count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="INVOICE_CREATED").count(), 1)
        self.assertEqual(database.session.query(Job).filter_by(kind="MAIL").count(), 2)

    def test_invalid_job_or_inconsistent_amount_cannot_commit_partial_invoice(self):
        for payload in [None, [], {}, {"order_id": True}, {"order_id": "1"}, {"order_id": 2147483647}, {"order_id": self.order.id, "extra": 1}]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                create_invoice(payload)
            database.session.rollback()
            self.assertEqual(database.session.query(Invoice).count(), 0)
        original = self.order.setup_amount
        self.order.setup_amount = original + Decimal("0.01")
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "Auftragsbetrag"):
            create_invoice({"order_id": self.order.id})
        database.session.rollback()
        self.assertEqual(database.session.query(Invoice).count(), 0)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="INVOICE_CREATED").count(), 0)
        self.assertEqual(database.session.query(Job).filter(Job.deduplication_key.like("invoice-mail:%")).count(), 0)

    def test_incomplete_seller_configuration_cannot_commit_invoice_or_mail(self):
        self.selected.billing.profile = {**self.selected.billing.profile, "iban": ""}
        database.session.commit()
        with self.assertRaises(BillingConfigurationError):
            create_invoice({"order_id": self.order.id})
        database.session.rollback()
        self.assertEqual(database.session.query(Invoice).count(), 0)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="INVOICE_CREATED").count(), 0)
        self.assertEqual(database.session.query(Job).filter(Job.deduplication_key.like("invoice-mail:%")).count(), 0)
