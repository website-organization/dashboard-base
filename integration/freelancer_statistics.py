from datetime import UTC, datetime, timedelta

from app.database import database
from app.freelancer_statistics import statistics_period
from app.models import Invoice, Job, LeadAssignment, Target, User
from integration.inventory_fixtures import InventoryCase
from integration.payment_fixtures import confirmed_invoice


class ActualFreelancerStatisticsCases(InventoryCase):
    def assign(self, index, status, observed, freelancer, invoice_status=None):
        if invoice_status:
            customer, _, invoice = confirmed_invoice(index)
            target = database.session.get(Target, customer.target_id)
            invoice.status = invoice_status
        else:
            target = Target(
                url="https://own-statistics.example.invalid",
                contact_person="Own statistics contact",
                email="own@example.invalid",
                phone_number="",
            )
            database.session.add(target)
            database.session.flush()
        target.telephone_status, target.email_approved = status, status == "EMAIL_APPROVED"
        database.session.add(LeadAssignment(target_id=target.id, freelancer_id=freelancer.id, assigned_at=observed))
        database.session.commit()

    def test_actual_sql_uses_assignment_berlin_days_and_limits_freelancer_to_own_commission(self):
        start, end = datetime(2026, 3, 28, 23, tzinfo=UTC), datetime(2026, 3, 29, 22, tzinfo=UTC)
        other = User(username="own-other-statistics-freelancer", role="FREELANCER", password_hash="unused-no-login")
        database.session.add(other)
        database.session.commit()
        for index, (observed, status, invoice) in enumerate(
            [
                (start - timedelta(microseconds=1), "REJECTED", None),
                (start, "EMAIL_APPROVED", "PAID"),
                (end - timedelta(microseconds=1), "NOT_REACHED", None),
                (end, "EMAIL_APPROVED", "PARTIAL"),
                (start + timedelta(hours=1), "NOT_CALLED", None),
            ],
            1,
        ):
            self.assign(index, status, observed, self.freelancer, invoice)
        self.assign(6, "EMAIL_APPROVED", start, other, "PAID")
        endpoint = "/api/freelancers/progress"
        selected = self.get(endpoint, freelancer_id=self.freelancer.id, **{"from": "2026-03-29", "to": "2026-03-29"})
        self.assertEqual(len(selected), 1)
        self.assertEqual(
            {key: selected[0][key] for key in ["assigned", "processed", "contacted", "approved", "paid", "commission_eur"]},
            {"assigned": 3, "processed": 2, "contacted": 1, "approved": 1, "paid": 1, "commission_eur": 50},
        )
        all_records = self.get(endpoint)
        self.assertEqual([(row["id"], row["assigned"], row["paid"]) for row in all_records], [(self.freelancer.id, 5, 1), (other.id, 1, 1)])
        own = self.freelancer_client.get(endpoint)
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.json, [all_records[0]])
        self.assertEqual(self.freelancer_client.get(endpoint, query_string={"freelancer_id": other.id}).status_code, 403)
        self.assertEqual(self.freelancer_client.get(endpoint, query_string={"freelancer_id": self.freelancer.id}).json, own.json)
        self.assertEqual(self.get(endpoint, freelancer_id=other.id), [all_records[1]])
        self.assertEqual(self.get(endpoint, **{"from": "2026-04-01", "to": "2026-04-01"})[0]["assigned"], 0)
        self.assertEqual(self.client.get(endpoint).status_code, 401)
        self.assertEqual(database.session.query(LeadAssignment).count(), 6)
        self.assertEqual([row.status for row in database.session.query(Invoice).order_by(Invoice.id)], ["PAID", "PARTIAL", "PAID"])
        self.assertEqual(database.session.query(Job).count(), 0)

    def test_actual_date_parser_and_api_reject_invalid_period_or_identity_without_data_changes(self):
        for day, hours, first, last in [
            ("2026-03-29", 23, datetime(2026, 3, 28, 23, tzinfo=UTC), datetime(2026, 3, 29, 22, tzinfo=UTC)),
            ("2026-10-25", 25, datetime(2026, 10, 24, 22, tzinfo=UTC), datetime(2026, 10, 25, 23, tzinfo=UTC)),
        ]:
            with self.subTest(berlin_day=day), self.application.test_request_context(query_string={"from": day, "to": day}):
                start, end = statistics_period()
                self.assertEqual((start.astimezone(UTC), end.astimezone(UTC)), (first, last))
                self.assertEqual((end.astimezone(UTC) - start.astimezone(UTC)).total_seconds(), hours * 3600)
        endpoint = "/api/freelancers/progress"
        for query, expected in [
            ({"from": "2026-01-01"}, 400),
            ({"to": "2026-01-01"}, 400),
            ({"from": "2026-02-29", "to": "2026-03-01"}, 400),
            ({"from": "2026-1-1", "to": "2026-01-01"}, 400),
            ({"from": "2026-01-02", "to": "2026-01-01"}, 400),
            ({"from": "9999-12-31", "to": "9999-12-31"}, 400),
            ({"freelancer_id": "x"}, 400),
            ({"freelancer_id": 0}, 400),
            ({"freelancer_id": -1}, 400),
            ({"freelancer_id": 2147483648}, 404),
            ({"freelancer_id": 2147483647}, 404),
            ({"freelancer_id": self.admin.id}, 404),
        ]:
            with self.subTest(query=query):
                self.assertEqual(self.admin_client.get(endpoint, query_string=query).status_code, expected)
        self.assertEqual(database.session.query(LeadAssignment).count(), 0)
        self.assertEqual(database.session.query(Invoice).count(), 0)
        self.assertEqual(database.session.query(Job).count(), 0)
