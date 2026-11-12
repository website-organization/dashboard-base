import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.database import database
from app.models import Job, MockBrowserTask, MockRunSite, Target, User
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualE2EVersionCases(E2ESequenceCase):
    def test_actual_early_browser_unavailability_still_records_executed_backend_and_start_before_failure(self):
        self.application.config["DASHBOARD_RELEASE"] = "d" * 40
        parent = self.tick(self.begin(["lead-flow"]))
        child = self.child(parent, "lead-flow")
        users = set(database.session.scalars(select(User.id)))
        targets = set(database.session.scalars(select(Target.id)))
        self.application.config["MOCK_BROWSER_RESPONSES"] = None
        child = self.tick(child)
        self.assertEqual(child.last_error, "ValueError")
        self.assertEqual(child.payload.get("backend_versions"), ["d" * 40])
        self.assertTrue(child.payload.get("execution_started_at"))
        self.assertNotIn("state", child.payload)
        self.assertEqual(set(database.session.scalars(select(User.id))), users)
        self.assertEqual(set(database.session.scalars(select(Target.id))), targets)

    def test_actual_lead_execution_records_release_changes_once_and_read_never_retrofits_old_runs(self):
        users = set(database.session.scalars(select(User.id)))
        targets = set(database.session.scalars(select(Target.id)))
        self.application.config["DASHBOARD_RELEASE"] = "a" * 40
        parent = self.tick(self.begin(["lead-flow"]))
        child = self.tick(self.child(parent, "lead-flow"))
        started = child.payload["execution_started_at"]
        self.assertEqual(child.payload["backend_versions"], ["a" * 40])
        self.application.config["DASHBOARD_RELEASE"] = "b" * 40
        child = self.tick(child)
        self.assertEqual(child.payload["backend_versions"], ["a" * 40, "b" * 40])
        self.assertEqual(child.payload["execution_started_at"], started)
        with self.subTest(case="same-release-retry-does-not-duplicate-version-or-start"):
            child = self.tick(child)
            self.assertEqual(child.payload["backend_versions"], ["a" * 40, "b" * 40])
            self.assertEqual(child.payload["execution_started_at"], started)
        self.application.config["DASHBOARD_RELEASE"] = "c" * 40
        with self.subTest(case="readonly-api-retains-executed-releases-and-start"):
            detail = self.admin_client.get(f"/api/e2e-tests/runs/lead-{child.id}").json
            self.assertEqual(detail["started_at"], started)
            self.assertEqual(detail["software_versions"], [{"component": "backend", "release": value * 40} for value in ["a", "b"]])
            database.session.expire_all()
            self.assertEqual(database.session.get(Job, child.id).payload["backend_versions"], ["a" * 40, "b" * 40])
        state = child.payload["state"]
        native = [{"component": name, "release": value * 40} for name, value in [("browser", "d"), ("admin", "e"), ("freelancer", "f")]]
        proof = {
            "id": state["task_id"],
            "jobId": child.id,
            "status": "FAILED",
            "checkedAt": datetime.now(UTC).isoformat(),
            "checks": [],
            "steps": [],
            "images": [],
            "error": "CONTROLLED_VERSION_PROTOCOL",
            "software_versions": native,
        }
        path = self.directory / "responses" / (state["task_id"] + ".json")
        path.write_text(json.dumps(proof))
        path.chmod(0o640)
        self.application.config["DASHBOARD_RELEASE"] = "b" * 40
        child = self.tick(child)
        with self.subTest(case="native-versions-survive-real-cleanup-and-terminal-failure"):
            self.assertEqual((child.status, child.payload["report"]["status"]), ("DONE", "FAILED"))
            detail = self.admin_client.get(f"/api/e2e-tests/runs/lead-{child.id}").json
            self.assertEqual(detail["software_versions"], [{"component": "backend", "release": value * 40} for value in ["a", "b"]] + native)
            self.assertEqual(detail["started_at"], started)
            self.assertEqual(set(database.session.scalars(select(User.id))), users)
            self.assertEqual(set(database.session.scalars(select(Target.id))), targets)
        legacy = self.lead(314)
        with self.subTest(case="legacy-record-never-claims-current-release-or-execution-start"):
            detail = self.admin_client.get(f"/api/e2e-tests/runs/lead-{legacy.id}").json
            self.assertEqual(detail["software_versions"], [])
            self.assertIsNone(detail["started_at"])

    def test_actual_website_worker_records_release_and_api_preserves_owned_native_and_publication_versions(self):
        self.application.config["DASHBOARD_RELEASE"] = "a" * 40
        parent = self.tick(self.begin(["website-flow"]))
        run = self.child(parent, "website-flow")
        job = database.session.scalar(select(Job).where(Job.deduplication_key == "mock-run:" + run.id))
        self.tick(job)
        database.session.refresh(run)
        started = run.report["started_at"]
        self.assertEqual(run.report["backend_versions"], ["a" * 40])
        self.application.config["DASHBOARD_RELEASE"] = "b" * 40
        self.tick(job)
        database.session.refresh(run)
        self.assertEqual(run.report["backend_versions"], ["a" * 40, "b" * 40])
        self.assertEqual(run.report["started_at"], started)
        with self.subTest(case="same-website-worker-release-preserves-first-start-and-version-list"):
            self.tick(job)
            database.session.refresh(run)
            self.assertEqual(run.report["backend_versions"], ["a" * 40, "b" * 40])
            self.assertEqual(run.report["started_at"], started)
        case = database.session.scalar(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.id))
        case.report = {**case.report, "initial": {"publication": {"commit": "c" * 40, "sequence": 41}}, "updated": None}
        now = datetime.now(UTC)
        native = [{"component": "browser", "release": "d" * 40}, {"component": "portal", "release": "e" * 40}]
        task = MockBrowserTask(
            id="f" * 32,
            case_id=case.id,
            operation="preview",
            version="1:" + "c" * 40 + ":41",
            status="FAILED",
            created_at=now,
            expires_at=now + timedelta(minutes=10),
            proof={"software_versions": native},
        )
        database.session.add(task)
        database.session.commit()
        self.application.config["DASHBOARD_RELEASE"] = "f" * 40
        before = json.dumps(run.report, sort_keys=True)
        for client, expected in [(self.client, 401), (self.freelancer_client, 403), (self.admin_client, 200)]:
            with self.subTest(status=expected):
                response = client.get("/api/e2e-tests/runs/website-" + run.id)
                self.assertEqual(response.status_code, expected)
                if expected == 200:
                    self.assertEqual(response.json["started_at"], started)
                    self.assertEqual(
                        response.json["software_versions"][:4], [{"component": "backend", "release": value * 40} for value in ["a", "b"]] + native
                    )
                    self.assertEqual(
                        response.json["software_versions"][4],
                        {"component": f"Website {case.slug} · Erste Version", "release": "c" * 40 + " · Paket 41"},
                    )
        database.session.expire_all()
        self.assertEqual(json.dumps(self.child(parent, "website-flow").report, sort_keys=True), before)
