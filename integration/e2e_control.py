from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.database import database
from app.models import AuditLog, Job, MockRun
from integration.e2e_fixtures import E2EControlCase


class ActualE2EControlCases(E2EControlCase):
    def test_website_test_and_admin_tests_share_exclusive_runtime_until_reset_is_complete(self):
        run = self.website(status="RESETTING")
        for suite, identifiers in [("lead-flow", []), ("unit", ["tax-exclusive"])]:
            with self.subTest(suite=suite):
                body = {"request_key": "a" * 32, "suite": suite, "test_ids": identifiers, "confirmed": True}
                response = self.admin_client.post("/api/tests/runs", json=body, headers=self.headers)
                self.assertEqual(response.status_code, 409)
                self.assertEqual(database.session.query(Job).count(), 0)
        run.status, run.active_slot = "FAILED", None
        database.session.commit()
        response = self.admin_client.post("/api/tests/runs", json=body, headers=self.headers)
        self.assertEqual(response.status_code, 202)

    def test_admin_test_blocks_website_start_before_mock_data_changes_but_exact_replay_stays_idempotent(self):
        self.setup_sites()
        self.lead(status="RUNNING")
        body = {"request_key": "b" * 32, "confirmed": True}
        response = self.admin_client.post("/api/mock-websites/runs", json=body, headers=self.headers)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(database.session.query(MockRun).count(), 0)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MOCK_RUN_REQUESTED").count(), 0)
        job = database.session.query(Job).one()
        job.status = "DONE"
        database.session.commit()
        first = self.admin_client.post("/api/mock-websites/runs", json=body, headers=self.headers)
        self.assertEqual(first.status_code, 202)
        second = self.admin_client.post("/api/mock-websites/runs", json=body, headers=self.headers)
        self.assertEqual((second.status_code, second.json["id"]), (202, first.json["id"]))
        self.assertEqual(database.session.query(MockRun).count(), 1)
        self.assertEqual(database.session.query(Job).filter_by(kind="MOCK_RUN").count(), 1)

    def test_concurrent_real_http_starts_cannot_create_both_legacy_e2e_runners(self):
        self.setup_sites()
        barrier = Barrier(2)
        username = self.admin.username
        database.session.remove()

        def start(website):
            with self.application.app_context():
                client = self.application.test_client()
                login = client.post("/api/login", json={"username": username, "password": "Own-Integration-Password!"})
                headers = {"X-CSRF-Token": login.json["csrf_token"]}
                body = {"request_key": ("c" if website else "d") * 32, "confirmed": True}
                if not website:
                    body.update(suite="lead-flow", test_ids=[])
                barrier.wait(timeout=10)
                response = client.post("/api/mock-websites/runs" if website else "/api/tests/runs", json=body, headers=headers)
                return response.status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(start, [True, False]))
        self.assertEqual(sorted(statuses), [202, 409])
        self.assertEqual(database.session.query(MockRun).count() + database.session.query(Job).filter_by(kind="ADMIN_TEST").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter(AuditLog.action.in_(["MOCK_RUN_REQUESTED", "ADMIN_TEST_REQUESTED"])).count(), 1)
