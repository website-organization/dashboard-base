import secrets
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine, text

from app.build_progress import BuildAlreadyRunning, build_lock
from app.database import database
from integration.support import IntegrationCase


class BuildLockPoolCases(IntegrationCase):
    def test_long_build_lock_keeps_postgres_exclusion_without_occupying_application_pool_slot(self):
        engine = create_engine(database.engine.url, pool_size=1, max_overflow=0, pool_timeout=0.5)
        self.addCleanup(engine.dispose)
        identifier = secrets.randbelow(1000000000) + 1000000000
        with patch("app.build_progress.database", SimpleNamespace(engine=engine)):
            with build_lock(identifier):
                self.assertEqual(engine.pool.checkedout(), 0)
                with engine.connect() as connection:
                    self.assertEqual(connection.scalar(text("SELECT 1")), 1)
                    self.assertFalse(connection.scalar(text("SELECT pg_try_advisory_lock(805120, :id)"), {"id": identifier}))
                with self.assertRaises(BuildAlreadyRunning), build_lock(identifier):
                    self.fail("The same build was allowed to run twice")
                self.assertEqual(engine.pool.checkedout(), 0)
            with engine.connect() as connection:
                self.assertTrue(connection.scalar(text("SELECT pg_try_advisory_lock(805120, :id)"), {"id": identifier}))
                self.assertTrue(connection.scalar(text("SELECT pg_advisory_unlock(805120, :id)"), {"id": identifier}))
