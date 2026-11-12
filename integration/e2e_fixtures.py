import json
import os
from datetime import UTC, datetime, timedelta

from sqlalchemy import null

from app.database import database
from app.mock_setup import ensure_mock_sites
from app.models import Job, MockRun
from app.test_cases.runtime_configuration import configure_own_runtime_files
from integration.fixtures import actors
from integration.support import IntegrationCase


class E2EControlCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.admin, self.freelancer = actors()
        self.admin_client = self.application.test_client()
        self.freelancer_client = self.application.test_client()
        response = self.admin_client.post("/api/login", json={"username": self.admin.username, "password": "Own-Integration-Password!"})
        self.headers = {"X-CSRF-Token": response.json["csrf_token"]}
        self.freelancer_client.post("/api/login", json={"username": self.freelancer.username, "password": "Own-Freelancer-Password!"})
        for name in ["requests", "responses"]:
            (self.directory / name).mkdir(mode=0o700)
        self.application.config.update(
            MOCK_BROWSER_REQUESTS=str(self.directory / "requests"),
            MOCK_BROWSER_RESPONSES=str(self.directory / "responses"),
            MOCK_BROWSER_UID=os.getuid(),
        )
        (self.directory / "responses" / ".ready").write_text(json.dumps({"protocol": 1, "uid": os.getuid(), "at": datetime.now(UTC).isoformat()}))

    def setup_sites(self):
        ensure_mock_sites(self.admin.id)
        configure_own_runtime_files(self.application, self.directory)

    def lead(self, index=1, status="PASSED", at=None, suite="lead-flow"):
        at = at or datetime(2026, 11, 10, 12, tzinfo=UTC) + timedelta(seconds=index)
        terminal = status in {"PASSED", "FAILED", "CANCELLED"}
        report = {"status": status, "checks": [], "completed_at": at.isoformat() if terminal else None}
        job = Job(
            kind="ADMIN_TEST",
            deduplication_key=f"own-e2e-history-{index}",
            status="DONE" if terminal else "PENDING",
            created_at=at,
            finished_at=at if terminal else None,
            payload={"suite": suite, "test_ids": [], "requested_at": at.isoformat(), "requested_by": self.admin.id, "report": report},
        )
        database.session.add(job)
        database.session.commit()
        return job

    def website(self, index=1, status="PASSED", at=None):
        at = at or datetime(2026, 11, 10, 12, tzinfo=UTC) + timedelta(seconds=index)
        active = status in {"QUEUED", "RUNNING", "RESETTING"}
        run = MockRun(
            id=f"{index:032x}",
            requested_by=self.admin.id,
            request_key=f"{index:032x}",
            status="FAILED" if status == "CANCELLED" else status,
            active_slot=1 if active else null(),
            error="ADMIN_CANCELLED" if status == "CANCELLED" else None,
            created_at=at,
            updated_at=at,
            completed_at=None if active else at,
            stage="RESETTING" if active else "COMPLETE",
        )
        database.session.add(run)
        database.session.commit()
        return run

    def get_history(self, **query):
        response = self.admin_client.get("/api/e2e-tests", query_string=query)
        self.assertEqual(response.status_code, 200)
        return response.json
