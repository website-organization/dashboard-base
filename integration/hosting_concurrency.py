from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.database import database
from app.hosting_capacity import HostingCapacityUnavailable, capacity_details, reservation_bytes
from app.hosting_policy import operating_headroom
from app.hosting_reservation import reserve_hosting
from app.models import Customer, HostingReservation, HostingServer
from integration.fixtures import approved_customer
from integration.hosting_fixtures import gibibyte, measured_server, publication
from integration.support import IntegrationCase


class ActualHostingConcurrencyCases(IntegrationCase):
    def test_parallel_customers_cannot_overbook_last_measured_slot(self):
        amount = 1024 * 1024
        required = reservation_bytes(amount)
        server = measured_server(free=operating_headroom(60 * gibibyte) + required)
        server_id = server.id
        customers = [approved_customer(index) for index in [1, 2]]
        records = [(customer.id, publication(customer)) for customer in customers]
        barrier = Barrier(2)

        def reserve(identifier, selected):
            with self.application.app_context():
                barrier.wait(timeout=10)
                try:
                    reservation = reserve_hosting(identifier, selected, amount)
                    result = ("RESERVED", reservation.id)
                    database.session.commit()
                    return result
                except HostingCapacityUnavailable:
                    database.session.rollback()
                    return "FULL", None
                finally:
                    database.session.remove()

        database.session.remove()
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(reserve, identifier, selected) for identifier, selected in records]
            outcomes = [future.result(timeout=20) for future in futures]
        self.assertEqual(sorted(outcome[0] for outcome in outcomes), ["FULL", "RESERVED"])
        self.assertEqual(database.session.query(HostingReservation).count(), 1)
        server = database.session.get(HostingServer, server_id)
        self.assertEqual(database.session.query(Customer).filter(Customer.hosting_server_id == server_id).count(), 1)
        self.assertEqual(capacity_details(server)["available_bytes"], 0)
        self.assertEqual(capacity_details(server)["reserved_bytes"], required)

    def test_parallel_repetition_for_same_customer_returns_one_reservation(self):
        measured_server()
        customer = approved_customer(1)
        identifier, selected = customer.id, publication(customer)
        barrier = Barrier(2)

        def reserve():
            with self.application.app_context():
                barrier.wait(timeout=10)
                try:
                    reservation = reserve_hosting(identifier, selected, 1024)
                    result = reservation.id
                    database.session.commit()
                    return result
                finally:
                    database.session.rollback()
                    database.session.remove()

        database.session.remove()
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(reserve) for _ in range(2)]
            identifiers = [future.result(timeout=20) for future in futures]
        self.assertEqual(identifiers[0], identifiers[1])
        self.assertEqual(database.session.query(HostingReservation).count(), 1)
