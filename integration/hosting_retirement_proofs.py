from datetime import UTC, datetime, timedelta

from app.database import database
from app.hosting_retirement import retire_hosting_reservations
from integration.hosting_retirement_fixtures import HostingRetirementCase


class ActualHostingRetirementProofCases(HostingRetirementCase):
    def test_missing_failed_forged_removed_and_stale_receipts_never_release_authorized_capacity(self):
        self.disable()
        reservation = self.selected.reservation
        retire_hosting_reservations()
        self.assertEqual(reservation.state, "PENDING")
        for changes in [
            {"status": "FAILED"},
            {"status": "REMOVED"},
            {"record_sha256": "0" * 64},
            {"server_id": "server2"},
            {"owner": "0" * 64},
            {"generation": self.selected.domain.publish_generation + 1},
            {"observed_at": (datetime.now(UTC) - timedelta(seconds=301)).isoformat()},
        ]:
            self.receipt(**changes)
            with self.subTest(changes=changes):
                retire_hosting_reservations()
                self.assertEqual(reservation.state, "PENDING")

    def test_measurement_before_receipt_is_retained_and_exact_same_timestamp_is_sufficient(self):
        self.disable()
        receipt = self.receipt()
        self.measured(receipt, difference=-1)
        retire_hosting_reservations()
        self.assertEqual(self.selected.reservation.state, "PENDING")
        self.measured(receipt, difference=0)
        retire_hosting_reservations()
        self.assertEqual(self.selected.reservation.state, "RELEASED")

    def test_release_still_present_in_latest_inventory_or_unknown_measurement_remains_reserved(self):
        self.disable()
        receipt = self.receipt()
        server, reservation = self.selected.server, self.selected.reservation
        original = dict(server.measurement)
        for changes in [
            {"measurement": None},
            {"last_error": "MEASUREMENT_UNAVAILABLE"},
            {"measured_at": datetime.now(UTC) - timedelta(seconds=121)},
            {"measurement": {**original, "websites": {self.selected.customer.slug: {"releases": [reservation.release]}}, "website_count": 1}},
        ]:
            previous = {key: getattr(server, key) for key in changes}
            for key, value in changes.items():
                setattr(server, key, value)
            database.session.commit()
            with self.subTest(changes=list(changes)):
                retire_hosting_reservations()
                self.assertEqual(reservation.state, "PENDING")
            for key, value in previous.items():
                setattr(server, key, value)
            database.session.commit()
        self.measured(receipt)
        retire_hosting_reservations()
        self.assertEqual(reservation.state, "RELEASED")

    def test_same_authorization_generation_or_missing_commit_cannot_prove_supersession(self):
        generation = self.disable()
        self.selected.reservation.authorized_generation = generation
        database.session.commit()
        self.receipt()
        retire_hosting_reservations()
        self.assertEqual(self.selected.reservation.state, "PENDING")
        self.selected.reservation.authorized_generation -= 1
        self.selected.domain.publish_commit = None
        database.session.commit()
        retire_hosting_reservations()
        self.assertEqual(self.selected.reservation.state, "PENDING")
