from copy import deepcopy
from datetime import UTC, datetime

from app.database import database
from app.models import Job
from integration.fixtures import actors
from integration.support import IntegrationCase


class ActualUnitHistoryCases(IntegrationCase):
    def job(self, index, status="PASSED", suite="unit", kind="ADMIN_TEST"):
        report = {"status": status, "checks": [], "completed_at": None if status == "QUEUED" else datetime.now(UTC).isoformat()}
        job = Job(
            kind=kind,
            deduplication_key="own-unit-history:" + str(index),
            status="PENDING" if status == "QUEUED" else "FAILED" if status == "FAILED" else "DONE",
            payload={"suite": suite, "test_ids": ["tax-exclusive"], "requested_at": datetime.now(UTC).isoformat(), "report": report},
        )
        database.session.add(job)
        database.session.commit()
        return job

    def login(self):
        admin, _ = actors()
        response = self.client.post("/api/login", json={"username": admin.username, "password": "Own-Integration-Password!"})
        self.assertEqual(response.status_code, 200)

    def test_actual_unit_history_reaches_old_reports_and_preserves_every_status_without_including_lead_or_other_jobs(self):
        self.login()
        own = [self.job(index, ["PASSED", "FAILED", "CANCELLED"][index % 3]) for index in range(25)]
        self.job(100, suite="lead-flow")
        self.job(101, kind="OWN_UNRELATED")
        before = {job.id: deepcopy(job.payload) for job in database.session.query(Job)}
        seen = []
        for page, count in [(1, 10), (2, 10), (3, 5), (4, 0)]:
            with self.subTest(page=page):
                response = self.client.get("/api/tests/history?page=" + str(page))
                self.assertEqual(response.status_code, 200)
                data = response.json
                self.assertEqual((data["total"], data["page"], data["page_size"], len(data["items"])), (25, page, 10, count))
                self.assertEqual(data["active"], [])
                seen.extend(item["id"] for item in data["items"])
                self.assertTrue(all(item["suite"] == "unit" for item in data["items"]))
        self.assertEqual(seen, [job.id for job in reversed(own)])
        statuses = self.client.get("/api/tests/history?page_size=50").json["items"]
        self.assertEqual({item["status"] for item in statuses}, {"PASSED", "FAILED", "CANCELLED"})
        self.assertEqual({job.id: job.payload for job in database.session.query(Job)}, before)

    def test_actual_old_active_unit_run_remains_visible_while_browsing_newer_finished_pages(self):
        self.login()
        active = self.job(0, "QUEUED")
        for index in range(1, 24):
            self.job(index)
        for page in [1, 2, 3]:
            with self.subTest(page=page):
                data = self.client.get("/api/tests/history?page=" + str(page)).json
                self.assertEqual([row["id"] for row in data["active"]], [active.id])
                self.assertEqual(data["active"][0]["status"], "QUEUED")
        self.assertNotIn(active.id, [row["id"] for row in self.client.get("/api/tests/history").json["items"]])
        active.payload = {**active.payload, "cancel_requested": True}
        database.session.commit()
        self.assertEqual(self.client.get("/api/tests/history").json["active"][0]["status"], "CANCELLING")

    def test_actual_unit_history_denies_other_roles_and_invalid_pages_without_exposing_reports(self):
        self.assertEqual(self.client.get("/api/tests/history").status_code, 401)
        self.login()
        self.assertEqual(self.client.get("/api/tests/history").json["total"], 0)
        for query in ["page=0", "page=-1", "page=2147483648", "page=x", "page_size=0", "page_size=11", "page_size=x"]:
            with self.subTest(query=query):
                self.assertEqual(self.client.get("/api/tests/history?" + query).status_code, 400)
        with self.client.session_transaction() as session:
            csrf = session["csrf_token"]
        response = self.client.post(
            "/api/login",
            json={"username": "own-integration-freelancer", "password": "Own-Freelancer-Password!"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/tests/history").status_code, 403)
