from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from sqlalchemy import select

from app.database import database
from app.hosting_capacity import current_measurement
from app.hosting_history import record_sample
from app.models import HostingReservation, HostingSample, HostingServer
from integration.collector_fixtures import HostingCollectorCase
from integration.fixtures import approved_customer


class ActualHostingCollectorCases(HostingCollectorCase):
    def test_actual_file_refresh_records_monotonic_rates_and_repetition_keeps_one_sample(self):
        self.refresh()
        self.assertEqual(self.server.measured_at, self.start)
        self.assertIsNone(self.server.measurement["network_rates"])
        self.assertEqual(len(self.samples()), 1)
        value = self.advanced()
        self.write(value)
        self.refresh()
        self.assertEqual(self.server.measured_at, datetime.fromisoformat(value["observed_at"]))
        self.assertEqual(self.server.measurement["observed_at"], value["observed_at"])
        self.assertEqual(self.server.measurement["network_rates"], {"rx_bytes_per_second": 100, "tx_bytes_per_second": 200})
        self.assertAlmostEqual(self.server.measurement["resource_rates"]["busy"], 0.2)
        before = dict(self.server.measurement)
        self.refresh()
        self.assertEqual(self.server.measurement, before)
        self.assertEqual(len(self.samples()), 2)

    def test_older_or_conflicting_same_timestamp_never_replaces_current_measurement(self):
        current = self.advanced()
        self.write(current)
        self.refresh()
        before = dict(self.server.measurement)
        for invalid in [self.value, {**current, "free_bytes": current["free_bytes"] - 1}]:
            self.write(invalid)
            with self.subTest(time=invalid["observed_at"], free=invalid["free_bytes"]):
                self.refresh()
                self.assertEqual(self.server.measurement, before)
                self.assertEqual(self.server.last_error, "MEASUREMENT_UNAVAILABLE")
                self.assertFalse(current_measurement(self.server))
                self.assertEqual(len(self.samples()), 1)
        self.write(current)
        self.refresh()
        self.assertIsNone(self.server.last_error)
        self.assertTrue(current_measurement(self.server))

    def test_invalid_or_missing_file_records_fault_without_erasing_last_valid_inventory(self):
        self.refresh()
        before = dict(self.server.measurement)
        for invalid in ["{", '{"version":2,"version":2}', {**self.value, "server_id": "server2"}]:
            self.write(invalid)
            with self.subTest(invalid=invalid):
                self.refresh()
                self.assertEqual((self.server.measurement, len(self.samples())), (before, 1))
                self.assertEqual(self.server.last_error, "MEASUREMENT_UNAVAILABLE")
        self.path.unlink()
        self.refresh()
        self.assertEqual(self.server.measurement, before)
        self.assertEqual(self.server.last_error, "MEASUREMENT_UNAVAILABLE")

    def test_confirmation_requires_exact_customer_release_and_measurement_after_creation(self):
        release = "000000000001-" + "a" * 40
        reservations, websites = [], {}
        for index, difference in enumerate([-1, 0, 1], 1):
            customer = approved_customer(index)
            reservation = HostingReservation(
                customer_id=customer.id,
                server_id=self.server.id,
                release=release,
                artifact_bytes=32,
                reserved_bytes=64,
                state="PENDING",
                created_at=self.start + timedelta(microseconds=difference),
            )
            database.session.add(reservation)
            reservations.append(reservation)
            websites[customer.slug] = {"releases": [release]}
        foreign = approved_customer(4)
        absent = HostingReservation(
            customer_id=foreign.id,
            server_id=self.server.id,
            release=release,
            artifact_bytes=32,
            reserved_bytes=64,
            state="PENDING",
            created_at=self.start - timedelta(seconds=1),
        )
        database.session.add(absent)
        database.session.commit()
        self.write({**self.value, "websites": websites, "website_count": 3})
        self.refresh()
        self.assertEqual([reservation.state for reservation in reservations], ["CONFIRMED", "CONFIRMED", "PENDING"])
        self.assertEqual(reservations[0].confirmed_at, self.start)
        self.assertEqual(absent.state, "PENDING")
        self.refresh()
        self.assertEqual(reservations[0].confirmed_at, self.start)

    def test_actual_locked_server_is_skipped_until_other_transaction_releases_it(self):
        database.session.rollback()
        with database.engine.connect() as connection:
            transaction = connection.begin()
            connection.execute(select(HostingServer).where(HostingServer.id == self.server.id).with_for_update())
            self.refresh()
            self.assertIsNone(self.server.measurement)
            self.assertEqual(len(self.samples()), 0)
            transaction.rollback()
        self.refresh()
        self.assertIsNotNone(self.server.measurement)
        self.assertEqual(len(self.samples()), 1)

    def test_sample_history_keeps_exact_thirty_day_boundary_and_identity_without_overwrite(self):
        now = datetime.now(UTC)
        cutoff = now - timedelta(days=30)
        for difference in [-1, 0, 1]:
            database.session.add(
                HostingSample(server_id=self.server.id, observed_at=cutoff + timedelta(microseconds=difference), value={"own": difference})
            )
        database.session.commit()
        with patch("app.hosting_history.datetime", wraps=datetime) as clock:
            clock.now.return_value = now
            record_sample(self.server, self.value, self.start)
            record_sample(self.server, {**self.value, "website_count": 999}, self.start)
            database.session.commit()
        samples = self.samples()
        self.assertEqual([sample.observed_at for sample in samples], [cutoff, cutoff + timedelta(microseconds=1), self.start])
        self.assertEqual(samples[-1].value["website_count"], 0)
        record_sample(self.server, {**self.value, "version": 1}, self.start + timedelta(seconds=1))
        database.session.commit()
        self.assertEqual(len(self.samples()), 3)

    def test_new_boot_and_interface_changes_do_not_reuse_previous_resource_or_network_rates(self):
        self.refresh()
        for seconds, interfaces in [(30, ["eth0"]), (60, ["eth1"])]:
            value = self.advanced(seconds)
            value["boot_id"] = "22345678-1234-1234-1234-123456789abc"
            value["network"]["interfaces"] = interfaces
            self.write(value)
            with self.subTest(seconds=seconds, interfaces=interfaces):
                self.refresh()
                self.assertIsNone(self.server.last_error)
                self.assertIsNone(self.server.measurement["network_rates"])
                self.assertIsNone(self.server.measurement["resource_rates"])
        self.assertEqual(len(self.samples()), 3)
