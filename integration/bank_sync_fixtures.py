import json
from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import Mock, patch
from xml.etree.ElementTree import tostring

from flask import g

from app.database import database
from app.queue import claim, enqueue
from app.test_cases.bank_xml import statement_xml
from integration.support import IntegrationCase


class BankSyncCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.today = date.today()
        self.now = datetime.combine(self.today, time(12), UTC)
        directory = self.directory / "bank"
        directory.mkdir(mode=0o700)
        self.configuration = {
            "directory": str(directory),
            "pin_file": None,
            "account_id": 1,
            "iban": "DE89370400440532013000",
            "first_date": (self.today - timedelta(days=2)).isoformat(),
            "interval_seconds": 300,
        }
        self.path = self.directory / "bank.json"
        self.save_configuration()
        self.application.config["BANK_CONFIG_FILE"] = str(self.path)
        self.payload = {"account": self.configuration["iban"]}
        self.job_id = enqueue("BANK_SYNC", "own-bank-sync", self.payload)
        database.session.commit()
        g.job_envelope = self.envelope = claim()
        self.addCleanup(g.pop, "job_envelope", None)
        self.provider = Mock()
        self.provider.statements.side_effect = self.statement
        boundary = patch("app.bank_sync.AqBankingClient", return_value=self.provider)
        self.factory = boundary.start()
        self.addCleanup(boundary.stop)
        for name in ["app.bank_sync.datetime", "app.bank_store.datetime"]:
            boundary = patch(name)
            boundary.start().now.return_value = self.now
            self.addCleanup(boundary.stop)

    def save_configuration(self):
        self.path.write_text(json.dumps(self.configuration))
        self.path.chmod(0o600)

    def statement(self, first, last):
        return tostring(statement_xml({"date": self.today.strftime("%Y%m%d"), "valutaDate": self.today.strftime("%Y%m%d")}))
