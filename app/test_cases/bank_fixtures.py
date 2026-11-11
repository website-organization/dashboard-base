import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask


class BankConfigurationCase(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="own-bank-test-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.configuration_path = self.directory / "configuration.json"
        self.pin_path = self.directory / "pin"
        self.pin_path.write_text("own-non-secret-test-pin")
        self.pin_path.chmod(0o600)
        self.configuration = {
            "directory": str(self.directory),
            "pin_file": str(self.pin_path),
            "account_id": 1,
            "iban": "DE89370400440532013000",
            "first_date": date.today().isoformat(),
            "interval_seconds": 300,
        }
        application = Flask(__name__)
        application.config.update(BANK_CONFIG_FILE=str(self.configuration_path), BANK_TIMEOUT=17)
        self.application = application
        context = application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.save()

    def save(self, value=...):
        self.configuration_path.write_text(json.dumps(self.configuration if value is ... else value))
        self.configuration_path.chmod(0o600)
