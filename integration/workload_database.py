from contextlib import ExitStack
from time import monotonic

from flask import g
from sqlalchemy import text

from app.database import database
from integration.support import IntegrationCase


class WorkloadDatabaseCases(IntegrationCase):
    def test_web_requests_keep_their_pool_when_background_capacity_is_exhausted(self):
        with self.application.app_context():
            primary = database.engine
            g.background_job = True
            background = database.engine
            self.assertIsNot(background.pool, primary.pool)
            self.assertIs(database.session().get_bind(), background)
            database.session.remove()
            capacity = background.pool.size() + background.pool._max_overflow
            try:
                with ExitStack() as held:
                    for _ in range(capacity):
                        connection = held.enter_context(background.connect())
                        connection.execute(text("SELECT 1"))
                    g.background_job = False
                    self.assertIs(database.session().get_bind(), primary)
                    started = monotonic()
                    response = self.client.get("/api/health")
                    self.assertEqual(response.status_code, 200)
                    self.assertLess(monotonic() - started, 2)
                    g.job_envelope = {"id": 1, "token": "own"}
                    self.assertIs(database.engine, background)
            finally:
                g.pop("job_envelope", None)
                g.pop("background_job", None)
                database.session.remove()
                background.dispose()
