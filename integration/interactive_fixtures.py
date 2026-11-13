from sqlalchemy import select

from app.database import database
from app.mock_run_schedule import schedule_mock_recovery
from app.models import Job, MockRun, MockRunSite
from integration.e2e_sequence_fixtures import E2ESequenceCase


class InteractiveCase(E2ESequenceCase):
    def start_interactive(self, mode="INTERACTIVE", key="f" * 32):
        body = {"confirmed": True, "request_key": key, "mode": mode}
        response = self.admin_client.post("/api/interactive-tests/runs", json=body, headers=self.headers)
        self.assertEqual(response.status_code, 202, response.json)
        return database.session.get(MockRun, response.json["id"])

    def interactive_case(self, run):
        return database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)).one()

    def advance_interactive(self, run):
        schedule_mock_recovery()
        job = database.session.scalars(select(Job).where(Job.deduplication_key == "mock-run:" + run.id)).one()
        self.tick(job)
        database.session.expire_all()
        return database.session.get(MockRun, run.id)

    def interactive_status(self, run):
        response = self.admin_client.get("/api/interactive-tests/runs")
        self.assertEqual(response.status_code, 200, response.json)
        return next(value for value in response.json["runs"] if value["id"] == run.id)

    def action(self, run, action, revision=None):
        selected = self.interactive_status(run)
        body = {"confirmed": True, "revision": selected["revision"] if revision is None else revision}
        return self.admin_client.post("/api/interactive-tests/runs/" + run.id + "/" + action, json=body, headers=self.headers)
