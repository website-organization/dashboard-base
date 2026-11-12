from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.database import database
from app.models import CustomerSubscription
from app.portal_subscription import ensure_subscription
from integration.payment_fixtures import confirmed_invoice
from integration.support import IntegrationCase


class ActualSubscriptionPeriodCases(IntegrationCase):
    def test_paid_invoice_creates_exact_calendar_year_including_leap_day_and_never_restarts_existing_period(self):
        customer, _, invoice = confirmed_invoice(1)
        with self.subTest(unpaid_invoice_never_starts_subscription=True):
            self.assertIsNone(ensure_subscription(invoice))
            database.session.commit()
            self.assertEqual(database.session.query(CustomerSubscription).count(), 0)
        examples = [
            ("2024-02-28T12:34:56+00:00", "2025-02-28T12:34:56+00:00"),
            ("2024-02-29T12:34:56+00:00", "2025-02-28T12:34:56+00:00"),
            ("2024-03-01T12:34:56+00:00", "2025-03-01T12:34:56+00:00"),
            ("2026-12-31T12:34:56+00:00", "2027-12-31T12:34:56+00:00"),
        ]
        for index, (initial, ending) in enumerate(examples, start=1):
            if index != 1:
                customer, _, invoice = confirmed_invoice(index)
            started, expected = datetime.fromisoformat(initial), datetime.fromisoformat(ending)
            invoice.status = "PAID"
            database.session.commit()
            with self.subTest(paid_start=initial, exact_end=ending), patch("app.portal_subscription.datetime") as clock:
                clock.now.return_value = started
                subscription = ensure_subscription(invoice)
                clock.now.assert_called_once_with(UTC)
                database.session.commit()
                database.session.expire_all()
                saved = database.session.get(CustomerSubscription, customer.id)
                self.assertEqual((saved.started_at, saved.paid_until), (started, expected))
                self.assertEqual(saved.invoice_id, invoice.id)
                clock.now.return_value = expected + timedelta(days=2)
                self.assertEqual(ensure_subscription(invoice).customer_id, subscription.customer_id)
                database.session.commit()
                database.session.expire_all()
                self.assertEqual((saved.started_at, saved.paid_until), (started, expected))
                self.assertEqual(database.session.query(CustomerSubscription).count(), index)
