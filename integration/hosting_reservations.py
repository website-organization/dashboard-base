from datetime import UTC, datetime, timedelta

from app.database import database
from app.hosting_capacity import HostingCapacityUnavailable, capacity_details, reservation_bytes
from app.hosting_policy import operating_headroom
from app.hosting_reservation import reserve_hosting
from app.models import HostingReservation
from integration.fixtures import approved_customer
from integration.hosting_fixtures import gibibyte, measured_server, publication
from integration.support import IntegrationCase


class ActualHostingReservationCases(IntegrationCase):
    def test_assignment_uses_measured_reserves_and_excludes_dashboard_previews(self):
        first = measured_server(1, cpu=0.6)
        better = measured_server(2, cpu=0.1)
        preview = measured_server(3, cpu=0, preview=True)
        customer = approved_customer(1)
        reservation = reserve_hosting(customer.id, publication(customer), 1024)
        self.assertEqual(reservation.server_id, better.id)
        self.assertEqual(customer.hosting_server_id, better.id)
        self.assertNotEqual(reservation.server_id, preview.id)
        self.assertNotEqual(reservation.server_id, first.id)
        self.assertEqual(reservation.reserved_bytes, reservation_bytes(1024))
        self.assertEqual(reservation.state, "PENDING")

    def test_identical_reservation_is_idempotent_and_excludes_own_pending_bytes(self):
        server = measured_server()
        customer = approved_customer(1)
        original = reserve_hosting(customer.id, publication(customer), 1024)
        database.session.commit()
        repeated = reserve_hosting(customer.id, publication(customer), 1024)
        self.assertEqual(original.id, repeated.id)
        self.assertEqual(database.session.query(HostingReservation).count(), 1)
        self.assertEqual(capacity_details(server)["reserved_bytes"], original.reserved_bytes)
        with self.assertRaises(ValueError):
            reserve_hosting(customer.id, publication(customer), 1025)
        self.assertEqual(original.artifact_bytes, 1024)
        self.assertEqual(original.reserved_bytes, reservation_bytes(1024))

    def test_invalid_publication_cannot_assign_server_or_create_reservation(self):
        measured_server()
        customer = approved_customer(1)
        valid = publication(customer)
        for changes in [{"slug": "other-site"}, {"commit": "bad"}, {"sequence": True}, {"sequence": -1}, {"sequence": 10**12}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                reserve_hosting(customer.id, {**valid, **changes}, 1024)
            self.assertIsNone(customer.hosting_server_id)
            self.assertEqual(database.session.query(HostingReservation).count(), 0)

    def test_unavailable_or_stale_measurement_prevents_assignment(self):
        server = measured_server()
        customer = approved_customer(1)
        for changes in [{"active": False}, {"last_error": "Own fault"}, {"measured_at": datetime.now(UTC) - timedelta(minutes=3)}]:
            originals = {key: getattr(server, key) for key in changes}
            try:
                for key, value in changes.items():
                    setattr(server, key, value)
                database.session.flush()
                with self.subTest(changes=changes), self.assertRaises(HostingCapacityUnavailable):
                    reserve_hosting(customer.id, publication(customer), 1024)
                self.assertIsNone(customer.hosting_server_id)
                self.assertEqual(database.session.query(HostingReservation).count(), 0)
            finally:
                for key, value in originals.items():
                    setattr(server, key, value)
                database.session.flush()

    def test_existing_binding_stays_on_server_and_released_reservation_reuses_identity(self):
        server = measured_server(1)
        customer = approved_customer(1)
        original = reserve_hosting(customer.id, publication(customer), 1024)
        database.session.commit()
        measured_server(2, cpu=0.01)
        server.active = False
        database.session.commit()
        self.assertEqual(reserve_hosting(customer.id, publication(customer), 1024).id, original.id)
        replacement = reserve_hosting(customer.id, publication(customer, sequence=2), 2048)
        self.assertEqual(replacement.server_id, server.id)
        database.session.commit()
        original.state, original.confirmed_at = "RELEASED", datetime.now(UTC)
        database.session.commit()
        repeated = reserve_hosting(customer.id, publication(customer), 1024)
        self.assertEqual((repeated.id, repeated.state, repeated.confirmed_at), (original.id, "PENDING", None))
        self.assertEqual(database.session.query(HostingReservation).count(), 2)

    def test_rollback_removes_both_reservation_and_customer_assignment(self):
        measured_server()
        customer = approved_customer(1)
        reserve_hosting(customer.id, publication(customer), 1024)
        self.assertIsNotNone(customer.hosting_server_id)
        database.session.rollback()
        self.assertIsNone(customer.hosting_server_id)
        self.assertEqual(database.session.query(HostingReservation).count(), 0)

    def test_storage_headroom_at_required_reservation_and_one_byte_neighbors(self):
        required = reservation_bytes(1024)
        for index, difference in enumerate([-1, 0, 1], 1):
            server = measured_server(index, free=operating_headroom(60 * gibibyte) + required + difference)
            customer = approved_customer(index)
            with self.subTest(difference=difference):
                if difference < 0:
                    with self.assertRaises(HostingCapacityUnavailable):
                        reserve_hosting(customer.id, publication(customer), 1024)
                    self.assertIsNone(customer.hosting_server_id)
                else:
                    reservation = reserve_hosting(customer.id, publication(customer), 1024)
                    self.assertEqual(reservation.server_id, server.id)
                    self.assertEqual(capacity_details(server)["available_bytes"], difference)
            server.active = False
            database.session.commit()
