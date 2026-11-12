from sqlalchemy import null

from app.database import database
from app.models import MockRunSite, MockSite
from app.payment_matching import imported_payment, matching_invoice
from integration.e2e_fixtures import E2EControlCase
from integration.payment_fixtures import booked_transaction, confirmed_invoice


class ActualMockPaymentBoundaryCases(E2EControlCase):
    def test_actual_invoice_matching_never_leaks_simulated_payment_across_real_or_foreign_run_boundaries(self):
        self.setup_sites()
        _, _, invoice = confirmed_invoice(1)
        _, _, foreign = confirmed_invoice(2)
        real = booked_transaction("own-real-boundary")
        simulated = booked_transaction("own-simulated-boundary", account="MOCK-ACCEPTANCE-LEDGER")
        real_payment, simulated_payment = imported_payment(real), imported_payment(simulated)
        database.session.commit()
        with self.subTest(unlinked_simulated_money_never_pays_real_invoice=True):
            self.assertEqual(matching_invoice(simulated_payment, simulated), (None, "MOCK_PAYMENT_BOUNDARY"))
            self.assertEqual(matching_invoice(real_payment, real), (invoice.id, None))
        run = self.website(1, status="RUNNING")
        site = database.session.query(MockSite).order_by(MockSite.slug).first()
        case = MockRunSite(run_id=run.id, slug=site.slug, invoice_id=invoice.id, customer_id=invoice.customer_id)
        database.session.add(case)
        database.session.commit()
        exact = {"source": "ADMIN_MOCK_ACCEPTANCE", "run_id": run.id, "case_id": case.id}
        simulated.details = exact
        database.session.commit()
        with self.subTest(active_own_case_accepts_only_exact_simulated_proof=True):
            self.assertEqual(matching_invoice(simulated_payment, simulated), (invoice.id, None))
            self.assertEqual(matching_invoice(real_payment, real), (None, "MOCK_PAYMENT_BOUNDARY"))
        for changes in [{"source": "OTHER"}, {"run_id": "f" * 32}, {"case_id": case.id + 1}, {"extra": True}]:
            with self.subTest(changed_proof=changes):
                simulated.details = {**exact, **changes}
                database.session.commit()
                self.assertEqual(matching_invoice(simulated_payment, simulated), (None, "MOCK_PAYMENT_BOUNDARY"))
        with self.subTest(own_simulated_proof_cannot_pay_unrelated_customer=True):
            simulated.details = exact
            simulated.reference = simulated_payment.reference = foreign.reference
            database.session.commit()
            self.assertEqual(matching_invoice(simulated_payment, simulated), (None, "MOCK_PAYMENT_BOUNDARY"))
        with self.subTest(terminal_run_cannot_reuse_simulated_ledger=True):
            simulated.reference = simulated_payment.reference = invoice.reference
            run.status, run.active_slot = "PASSED", null()
            database.session.commit()
            self.assertEqual(matching_invoice(simulated_payment, simulated), (None, "MOCK_PAYMENT_BOUNDARY"))
            self.assertEqual(matching_invoice(real_payment, real), (invoice.id, None))
        self.assertIsNone(real_payment.invoice_id)
        self.assertIsNone(simulated_payment.invoice_id)
        self.assertEqual(invoice.status, "OPEN")
        self.assertEqual(foreign.status, "OPEN")
