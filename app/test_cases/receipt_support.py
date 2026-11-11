import hashlib
import json
import os
import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from flask import Flask

from app.domain_receipts import deployment_receipt
from app.domain_requests import domain_record_text


class ReceiptCase(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="own-domain-receipt-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.root.chmod(0o700)
        self.application = Flask(__name__)
        self.application.config.update(WEBSITE_DOMAIN_STATUS_DIRECTORY=str(self.root), WEBSITE_DOMAIN_RECEIPT_UID=os.getuid())
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.owner = "a" * 64
        self.record = {"version": 2, "generation": 1, "hostname": "own.example.org", "enabled": False, "artifact": None}
        self.now = datetime(2026, 6, 1, tzinfo=UTC)
        self.receipt = {
            "version": 1,
            "owner": self.owner,
            "generation": 1,
            "record_sha256": hashlib.sha256(domain_record_text(self.record).encode()).hexdigest(),
            "hostname": self.record["hostname"],
            "enabled": False,
            "status": "APPLIED",
            "applied_commit": "b" * 40,
            "observed_at": self.now.isoformat(),
        }
        self.path = self.root / (self.owner + ".json")

    def write(self, value=None):
        self.path.write_text(json.dumps(self.receipt if value is None else value))
        self.path.chmod(0o600)

    def read(self):
        with patch("app.domain_receipts.datetime", wraps=datetime) as clock:
            clock.now.return_value = self.now
            return deployment_receipt(self.owner, self.record)
