import base64
import os
import secrets
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app import create_app
from app.database import database


def test_database_url():
    supplied = os.environ.get("TEST_DATABASE_URL")
    if supplied:
        return supplied
    path = Path(".local/dev.env")
    values = dict(line.split("=", 1) for line in path.read_text().splitlines()) if path.is_file() else {}
    value = values.get("DATABASE_URL")
    if not value or make_url(value).host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Explizite TEST_DATABASE_URL oder lokale Entwicklungsdatenbank erforderlich")
    return value


@contextmanager
def isolated_application():
    schema = "integration_" + secrets.token_hex(12)
    url = test_database_url()
    engine = create_engine(url)
    application = None
    with engine.begin() as connection:
        connection.execute(text("CREATE SCHEMA " + schema))
    try:
        with TemporaryDirectory(prefix="dashboard-integration-") as location:
            application = create_app(
                {
                    "TESTING": True,
                    "SQLALCHEMY_DATABASE_URI": url,
                    "SQLALCHEMY_ENGINE_OPTIONS": {"connect_args": {"options": "-csearch_path=" + schema}},
                    "MASTER_KEY": base64.b64encode(b"test-key" * 4).decode(),
                    "MASTER_KEY_FILE": None,
                    "INITIAL_ADMIN_BOOTSTRAP": False,
                    "SESSION_COOKIE_SECURE": False,
                    "GMAIL_CREDENTIALS_FILE": None,
                    "BANK_CONFIG_FILE": None,
                    "WEBSITE_RUNNER_DIRECTORY": str(Path(location) / "runner"),
                    "WEBSITE_STORAGE_DIRECTORY": None,
                    "WEBSITE_PRODUCTION_STORAGE_DIRECTORY": None,
                    "WEBSITE_ARTIFACT_EXPORT_DIRECTORY": location,
                    "WEBSITE_HOSTING_DIRECTORY": None,
                    "WEBSITE_DOMAIN_STATUS_DIRECTORY": None,
                    "WEBSITE_GIT_KEY_FILE": None,
                    "WEBSITE_GIT_CREDENTIAL_FILE": None,
                    "MOCK_BROWSER_REQUESTS": None,
                    "MOCK_BROWSER_RESPONSES": None,
                }
            )
            with application.app_context():
                database.create_all()
                yield application, Path(location)
    finally:
        if application is not None:
            with application.app_context():
                database.session.remove()
                database.engine.dispose()
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA " + schema + " CASCADE"))
        engine.dispose()


class IntegrationCase(unittest.TestCase):
    def setUp(self):
        self.fixture = isolated_application()
        self.application, self.directory = self.fixture.__enter__()
        self.addCleanup(self.fixture.__exit__, None, None, None)
        self.client = self.application.test_client()
