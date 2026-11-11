from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.build_progress import JobLeaseLost
from app.database import database
from app.hosting_retirement import retire_customer_reservations, retire_hosting_reservations
from app.models import Job
from integration.domain_fixtures import claim_domain
from integration.fixtures import approved_customer
from integration.hosting_retirement_fixtures import HostingRetirementCase


class ActualHostingRetirementCases(HostingRetirementCase):
    def test_unused_unauthorized_reservation_is_released_while_current_and_confirmed_stay(self):
        old = self.reservation()
        confirmed = self.reservation(sequence=2, generation=self.selected.domain.publish_generation, state="CONFIRMED")
        current = self.selected.reservation
        before = (current.release, current.artifact_bytes, current.reserved_bytes, current.authorized_generation)
        retire_hosting_reservations()
        self.assertEqual((old.state, current.state, confirmed.state), ("RELEASED", "PENDING", "CONFIRMED"))
        retire_hosting_reservations()
        self.assertEqual((current.release, current.artifact_bytes, current.reserved_bytes, current.authorized_generation), before)

    def test_pending_requested_release_and_accepted_candidate_are_both_retained(self):
        requested = self.reservation(sequence=2)
        request = deepcopy(self.selected.domain.publish_request)
        request["intent"]["publication"] = {**request["intent"]["publication"], "sequence": 2, "commit": "b" * 40}
        self.selected.domain.publish_request = request
        database.session.commit()
        retire_hosting_reservations()
        self.assertEqual((requested.state, self.selected.reservation.state), ("PENDING", "PENDING"))

    def test_customer_scoped_retirement_preserves_other_customer_reservations(self):
        own = self.reservation()
        other_customer = approved_customer(2)
        other = self.reservation(customer=other_customer)
        retire_customer_reservations(self.selected.customer, self.selected.domain, {self.selected.server.id: self.selected.server})
        database.session.commit()
        self.assertEqual((own.state, other.state), ("RELEASED", "PENDING"))

    def test_expired_worker_cannot_release_even_previously_unauthorized_reservation(self):
        own = self.reservation()
        claim_domain(self, self.selected)
        database.session.get(Job, self.selected.job.id).lease_until = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        with self.assertRaises(JobLeaseLost):
            retire_hosting_reservations()
        database.session.rollback()
        self.assertEqual(own.state, "PENDING")

    def test_newer_matching_receipt_and_measured_absence_release_old_authorized_reservation(self):
        selected = self.selected
        before = (selected.preview.release / "index.html").read_bytes()
        old_generation = selected.reservation.authorized_generation
        generation = self.disable()
        self.assertGreater(generation, old_generation)
        receipt = self.receipt()
        self.assertEqual(receipt["generation"], generation)
        retire_hosting_reservations()
        self.assertEqual(selected.reservation.state, "RELEASED")
        self.assertEqual((selected.preview.release / "index.html").read_bytes(), before)
        retire_hosting_reservations()
        self.assertEqual(selected.reservation.state, "RELEASED")
