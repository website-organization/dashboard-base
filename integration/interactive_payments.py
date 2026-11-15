from sqlalchemy import select

from app.database import database
from app.interactive_state import save_interactive_control
from app.mock_reset_state import prepare_case_reset
from app.mock_run_payment import pay_mock_invoice
from app.models import BankTransaction, MockRun, MockRunSite, Payment
from app.payment_matching import automatic_assignment, imported_payment
from integration.interactive_financial_fixtures import InteractiveFinancialCase
from integration.payment_fixtures import booked_transaction, confirmed_invoice


class ActualInteractivePaymentCases(InteractiveFinancialCase):
    def test_simulated_payment_appears_in_normal_table_with_exact_test_invoice_customer_and_amount_without_duplicates(self):
        for _ in range(2):
            self.assertEqual(pay_mock_invoice(self.case.id), self.payment_id)
            page = self.payment_page()
            self.assertEqual((page["total"], len(page["items"])), (1, 1))
            row = page["items"][0]
            self.assertEqual((row["id"], row["simulated"], row["status"]), (self.payment_id, True, "MATCHED"))
            self.assertEqual((row["amount"], row["currency"], row["reference"]), ("150.00", "EUR", self.invoice.reference))
            self.assertEqual((row["customer_id"], row["invoice_id"]), (self.customer.access_code, self.invoice.id))
            self.assertEqual((row["invoice_status"], row["invoice_received_amount"]), ("PAID", "150.00"))
            self.assertIsNotNone(row["booking_date"])
        self.assertEqual(self.case.report["payment"]["payment_id"], self.payment_id)
        self.assertEqual(database.session.query(Payment).count(), 1)
        self.assertEqual(database.session.query(BankTransaction).count(), 1)
        self.assertEqual(self.payment_page(status="MATCHED", needs_review="false")["total"], 1)

    def test_payment_remains_visible_after_fourth_and_later_updates_and_new_session_until_explicit_cleanup(self):
        run_id, case_id, invoice_id = self.run.id, self.case.id, self.invoice.id
        for count in [1, 3, 4, 9]:
            save_interactive_control(self.run, updates=count, status="PAUSED", waiting_for="UPDATE")
            database.session.commit()
            database.session.remove()
            row = self.payment_page()["items"][0]
            self.assertEqual((row["id"], row["invoice_id"]), (self.payment_id, invoice_id))
            self.run, self.case = database.session.get(MockRun, run_id), database.session.get(MockRunSite, case_id)
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        self.assertEqual(self.payment_page()["total"], 1)
        prepare_case_reset(self.case.id)
        self.assertEqual(self.payment_page()["total"], 0)
        self.assertEqual(database.session.query(Payment).count(), 0)
        self.assertEqual(database.session.query(BankTransaction).count(), 0)

    def test_cleanup_removes_only_owned_simulated_ledger_and_preserves_foreign_real_payment(self):
        _, _, invoice = confirmed_invoice(90)
        transaction = booked_transaction("own-foreign-real", reference=invoice.reference)
        payment = imported_payment(transaction)
        automatic_assignment(payment)
        database.session.commit()
        previous = (payment.id, payment.version, payment.invoice_id, transaction.id, transaction.amount)
        self.assertEqual(self.payment_page()["total"], 2)
        self.assertFalse(next(row for row in self.payment_page()["items"] if row["id"] == payment.id)["simulated"])
        self.assertEqual(self.action(self.run, "cleanup").status_code, 200)
        prepare_case_reset(self.case.id)
        self.assertEqual([row["id"] for row in self.payment_page()["items"]], [payment.id])
        database.session.expire_all()
        self.assertEqual((payment.id, payment.version, payment.invoice_id, transaction.id, transaction.amount), previous)
        self.assertIsNone(database.session.get(Payment, self.payment_id))
        self.assertEqual(list(database.session.scalars(select(BankTransaction.id))), [transaction.id])
