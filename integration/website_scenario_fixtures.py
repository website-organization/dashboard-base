from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from flask import g
from sqlalchemy import select

from app.database import database
from app.models import Job
from app.queue import claim, finish
from integration.e2e_sequence_fixtures import E2ESequenceCase


class WebsiteScenarioCase(E2ESequenceCase):
    @contextmanager
    def own_phase_lease(self, job):
        for row in database.session.scalars(select(Job).where(Job.status == "PENDING")):
            row.available_at = datetime.now(UTC) + timedelta(hours=1)
        job.available_at = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        g.job_envelope = envelope = claim()
        self.assertEqual(envelope["id"], job.id)
        try:
            yield
        finally:
            database.session.rollback()
            finish(envelope)
            g.pop("job_envelope", None)
