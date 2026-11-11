import json
import os
import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from flask import Flask


def measurement(server):
    return {
        "version": 2,
        "server_id": server.id,
        "ipv4": server.ipv4,
        "observed_at": datetime.now(UTC).isoformat(),
        "boot_id": "12345678-1234-1234-1234-123456789abc",
        "uptime_seconds": 10000,
        "total_bytes": 60 * 1024**3,
        "used_bytes": 20 * 1024**3,
        "free_bytes": 39 * 1024**3,
        "website_count": 0,
        "websites": {},
        "network": {"interfaces": ["eth0"], "rx_bytes": 1000, "tx_bytes": 2000},
        "resources": {
            "cpu": {"cores": 1, "total_ticks": 10000, "idle_ticks": 8000, "steal_ticks": 0, "load": [0.2, 0.2, 0.2]},
            "memory": {"total_bytes": 4 * 1024**3, "available_bytes": 3 * 1024**3, "swap_total_bytes": 0, "swap_free_bytes": 0},
            "network": {"rx_errors": 0, "tx_errors": 0, "rx_dropped": 0, "tx_dropped": 0, "reported_link_bps": None},
            "origin": {"status": 204, "seconds": 0.002, "error": None},
            "requests": {"window_seconds": 300, "requests": 10, "server_errors": 0, "response_p95_seconds": 0.03, "complete": True},
        },
    }


class MeasurementCase(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="own-hosting-measurement-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / "own-hosting"
        self.production = self.root / "production-websites"
        self.production.mkdir(parents=True, mode=0o700)
        self.metrics = self.root / "hosting-metrics"
        self.metrics.mkdir(mode=0o700)
        self.path = self.metrics / "status.json"
        self.server = SimpleNamespace(id="server1", ipv4="213.165.93.96", role="PRODUCTION")
        self.value = measurement(self.server)
        application = Flask(__name__)
        application.config.update(WEBSITE_PRODUCTION_STORAGE_DIRECTORY=str(self.production), WEBSITE_DOMAIN_RECEIPT_UID=os.getuid())
        context = application.app_context()
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        self.configuration = application.config
        self.store()

    def store(self, content=None):
        self.path.write_text(json.dumps(self.value) if content is None else content)
        self.path.chmod(0o600)
