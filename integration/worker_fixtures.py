from unittest.mock import patch

from app.database import database
from app.models import Job
from app.queue import enqueue
from app.workflows import handlers
from integration.support import IntegrationCase


class WorkerCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.payload = {"own": "isolated-worker-payload"}
        self.identifier = enqueue("WEBSITE_HEALTH", "own-worker-job", self.payload)
        database.session.commit()

    def handler(self, operation):
        return patch.dict(handlers, {"WEBSITE_HEALTH": operation})

    def record(self):
        database.session.expire_all()
        return database.session.get(Job, self.identifier)
