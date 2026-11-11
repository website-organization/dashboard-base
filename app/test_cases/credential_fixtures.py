import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask


class CredentialCase(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="own-service-access-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.path = self.directory / "own-credentials.json"
        self.application = Flask(__name__)
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)

    def save(self, value):
        self.path.write_text(json.dumps(value))
        self.path.chmod(0o600)
