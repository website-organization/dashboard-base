import json
import os
from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.database import database
from app.hosting_refresh import refresh_hosting_measurements
from app.models import HostingSample, HostingServer
from app.test_cases.measurement_fixtures import measurement
from integration.support import IntegrationCase


class HostingCollectorCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.root = self.directory / "own-hosting"
        self.production = self.root / "production-websites"
        self.production.mkdir(parents=True, mode=0o700)
        self.metrics = self.root / "hosting-metrics"
        self.metrics.mkdir(mode=0o700)
        self.path = self.metrics / "status.json"
        self.application.config.update(WEBSITE_PRODUCTION_STORAGE_DIRECTORY=str(self.production), WEBSITE_DOMAIN_RECEIPT_UID=os.getuid())
        self.server = HostingServer(
            id="server1",
            position=1,
            role="PRODUCTION",
            ipv4="213.165.93.96",
            active=True,
            bandwidth_ceiling_bps=1_000_000_000,
            bandwidth_source="Own controlled fixture bound",
        )
        database.session.add(self.server)
        database.session.commit()
        self.start = datetime.now(UTC) - timedelta(seconds=90)
        self.value = measurement(self.server)
        self.value["observed_at"] = self.start.isoformat()
        self.write(self.value)

    def advanced(self, seconds=30):
        value = deepcopy(self.value)
        value["observed_at"] = (self.start + timedelta(seconds=seconds)).isoformat()
        value["uptime_seconds"] += seconds
        value["network"]["rx_bytes"] += seconds * 100
        value["network"]["tx_bytes"] += seconds * 200
        value["resources"]["cpu"]["total_ticks"] += seconds * 100
        value["resources"]["cpu"]["idle_ticks"] += seconds * 80
        return value

    def write(self, value):
        self.path.write_text(value if isinstance(value, str) else json.dumps(value))
        self.path.chmod(0o600)

    def refresh(self):
        refresh_hosting_measurements()
        database.session.expire_all()

    def samples(self):
        return database.session.query(HostingSample).order_by(HostingSample.observed_at).all()
