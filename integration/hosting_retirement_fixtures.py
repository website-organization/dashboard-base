import hashlib
import json
import os
from datetime import UTC, datetime, timedelta

from app.database import database
from app.domain_requests import domain_owner, domain_record, domain_record_text, request_domain_publish
from app.models import HostingReservation
from integration.domain_fixtures import ready_domain
from integration.support import IntegrationCase


class HostingRetirementCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = ready_domain(self)
        self.root = self.directory / "own-hosting"
        self.production = self.root / "production-websites"
        self.production.mkdir(parents=True, mode=0o700)
        self.receipts = self.root / "domain-status"
        self.receipts.mkdir(mode=0o700)
        self.application.config.update(WEBSITE_PRODUCTION_STORAGE_DIRECTORY=str(self.production), WEBSITE_DOMAIN_RECEIPT_UID=os.getuid())
        self.owner = domain_owner(self.selected.customer.id)
        self.path = self.receipts / (self.owner + ".json")
        self.selected.server.measurement = {**self.selected.server.measurement, "website_count": 0}
        database.session.commit()

    def reservation(self, sequence=0, generation=None, state="PENDING", customer=None, server=None):
        customer = customer or self.selected.customer
        server = server or self.selected.server
        reservation = HostingReservation(
            customer_id=customer.id,
            server_id=server.id,
            release=f"{sequence:012d}-" + "b" * 40,
            artifact_bytes=32,
            reserved_bytes=64,
            authorized_generation=generation,
            state=state,
        )
        database.session.add(reservation)
        database.session.commit()
        return reservation

    def disable(self):
        selected = self.selected
        selected.invoice.status = "PARTIAL"
        request_domain_publish(selected.customer, selected.domain)
        selected.domain.publish_commit = "d" * 40
        database.session.commit()
        return selected.domain.publish_generation

    def receipt(self, **changes):
        domain = self.selected.domain
        request = domain.publish_request
        record = domain_record(domain.publish_generation, request["intent"], request.get("artifact"), request.get("capacity"))
        value = {
            "version": 1,
            "owner": self.owner,
            "generation": record["generation"],
            "hostname": record["hostname"],
            "enabled": record["enabled"],
            "server_id": record["server_id"],
            "status": "APPLIED",
            "applied_commit": domain.publish_commit,
            "record_sha256": hashlib.sha256(domain_record_text(record).encode()).hexdigest(),
            "observed_at": datetime.now(UTC).isoformat(),
            **changes,
        }
        self.path.write_text(json.dumps(value))
        self.path.chmod(0o600)
        self.measured(value)
        return value

    def measured(self, receipt, difference=0):
        server = self.selected.server
        observed = datetime.fromisoformat(receipt["observed_at"]) + timedelta(microseconds=difference)
        server.measured_at = observed
        server.measurement = {**server.measurement, "observed_at": observed.isoformat()}
        database.session.commit()
