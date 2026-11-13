import secrets

from sqlalchemy import select

from app.database import database
from app.mock_catalog import mock_definitions
from app.mock_run_reset import begin_reset, reset_mock_run
from app.mock_run_state import begin_mock_run
from app.models import MockSite
from integration.e2e_fixtures import E2EControlCase


class MockFreelancerCase(E2EControlCase):
    def setUp(self):
        super().setUp()
        self.setup_sites()

    def sites(self):
        return list(database.session.scalars(select(MockSite).where(MockSite.slug.in_(mock_definitions)).order_by(MockSite.slug)))

    def clean_standard_run(self):
        run = begin_mock_run(self.admin.id, secrets.token_hex(16))
        begin_reset(run.id, "ADMIN_CANCELLED")
        for _ in range(6):
            if run.active_slot is None:
                break
            reset_mock_run(run.id)
        self.assertIsNone(run.active_slot)
        self.assertEqual(run.error, "ADMIN_CANCELLED")
        return run
