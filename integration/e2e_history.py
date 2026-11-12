from datetime import UTC, datetime

from app.admin_test_runs import test_run_record
from app.database import database
from app.mock_run_views import run_record
from app.models import AuditLog, Job, MockRun
from integration.e2e_fixtures import E2EControlCase


class ActualE2EHistoryCases(E2EControlCase):
    def test_active_and_previous_results_remain_distinct_and_unfinished_cancel_stays_active(self):
        old = self.lead(1)
        current = self.lead(2, "RUNNING")
        page = self.get_history(status="PASSED")
        self.assertEqual([row["id"] for row in page["items"]], ["lead-" + str(old.id)])
        self.assertEqual([(row["id"], row["status"]) for row in page["active"]], [("lead-" + str(current.id), "RUNNING")])
        current.payload = {**current.payload, "cancel_requested": True}
        database.session.commit()
        self.assertEqual(self.get_history()["active"][0]["status"], "CANCELLING")
        current.payload = {**current.payload, "report": {"status": "CANCELLED", "checks": [], "completed_at": current.created_at.isoformat()}}
        current.status = "DONE"
        database.session.commit()
        self.assertEqual(self.get_history(status="CANCELLED")["total"], 1)
        self.assertEqual(self.get_history()["active"], [])
        for status, expected in [("PENDING", "QUEUED"), ("RUNNING", "RUNNING"), ("DONE", "FAILED")]:
            with self.subTest(job_status=status):
                current.status = status
                current.payload = {**current.payload, "cancel_requested": False, "report": {"status": "UNKNOWN", "checks": []}}
                database.session.commit()
                items = self.get_history()["items"]
                self.assertEqual(next(row["status"] for row in items if row["id"] == "lead-" + str(current.id)), expected)

    def test_history_retains_all_legacy_runs_with_stable_cross_scenario_pagination_and_exact_details(self):
        statuses = ["PASSED", "FAILED", "CANCELLED"]
        for index in range(1, 36):
            self.lead(index, statuses[index % 3])
        for index in range(1, 13):
            self.website(index, statuses[index % 3])
        unit = self.lead(100, suite="unit")
        pages = [self.get_history(page=page, page_size=10) for page in range(1, 6)]
        identifiers = [row["id"] for page in pages for row in page["items"]]
        self.assertEqual((pages[0]["total"], len(identifiers), len(set(identifiers)), len(pages[-1]["items"])), (47, 47, 47, 7))
        self.assertNotIn("lead-" + str(unit.id), identifiers)
        self.assertEqual({row["status"] for page in pages for row in page["items"]}, set(statuses))
        self.assertEqual(self.get_history(page=2147483647)["items"], [])
        lead = database.session.query(Job).filter(Job.payload["suite"].as_string() == "lead-flow").first()
        website = database.session.query(MockRun).first()
        for identifier, key, expected in [
            ("lead-" + str(lead.id), "lead", test_run_record(lead)),
            ("website-" + website.id, "website", run_record(website)),
        ]:
            with self.subTest(identifier=identifier):
                details = self.admin_client.get("/api/e2e-tests/runs/" + identifier)
                self.assertEqual(details.status_code, 200)
                self.assertEqual(details.json[key], expected)
        self.assertEqual(database.session.query(Job).count(), 36)
        self.assertEqual(database.session.query(MockRun).count(), 12)
        self.assertEqual(database.session.query(AuditLog).count(), 0)

    def test_history_filters_scenario_result_and_inclusive_berlin_dates_without_hiding_active_run(self):
        self.lead(1, "PASSED", datetime(2026, 3, 28, 23, tzinfo=UTC))
        self.lead(2, "FAILED", datetime(2026, 3, 29, 21, 59, 59, 999999, tzinfo=UTC))
        self.lead(3, "CANCELLED", datetime(2026, 3, 29, 22, tzinfo=UTC))
        self.website(4, "PASSED", datetime(2026, 3, 28, 22, 59, 59, 999999, tzinfo=UTC))
        active = self.website(5, "RESETTING")
        page = self.get_history(from_date="2026-03-29", to_date="2026-03-29")
        self.assertEqual((page["total"], {row["status"] for row in page["items"]}), (2, {"PASSED", "FAILED"}))
        self.assertEqual([row["id"] for row in page["active"]], ["website-" + active.id])
        for query, expected in [({"scenario": "lead-flow"}, 3), ({"scenario": "website-flow"}, 2), ({"status": "CANCELLED"}, 1)]:
            with self.subTest(query=query):
                self.assertEqual(self.get_history(**query)["total"], expected)

    def test_history_rejects_invalid_query_and_unknown_or_non_e2e_detail_without_changing_data(self):
        unit = self.lead(suite="unit")
        for query in [
            {"scenario": "unit"},
            {"status": "DONE"},
            {"page": 0},
            {"page": 2147483648},
            {"page": "1.0"},
            {"page_size": 30},
            {"from_date": "2026-1-1"},
            {"from_date": "2026-02-29"},
            {"to_date": "9999-12-31"},
            {"from_date": "2026-11-12", "to_date": "2026-11-11"},
            {"from_date": "2026-11-12T00:00:00Z"},
        ]:
            with self.subTest(query=query):
                self.assertEqual(self.admin_client.get("/api/e2e-tests", query_string=query).status_code, 400)
        for identifier in ["unit-1", "lead-0", "lead-999999999999", "lead-2147483647", "website-" + "f" * 32, "lead-" + str(unit.id)]:
            with self.subTest(identifier=identifier):
                self.assertEqual(self.admin_client.get("/api/e2e-tests/runs/" + identifier).status_code, 404)
        self.assertEqual(database.session.query(Job).count(), 1)
        self.assertEqual(database.session.query(MockRun).count(), 0)

    def test_history_and_details_require_actual_admin_and_preserve_failed_job_over_green_child_report(self):
        job = self.lead()
        job.status = "FAILED"
        database.session.commit()
        self.assertEqual(self.get_history()["items"][0]["status"], "FAILED")
        for path in ["/api/e2e-tests", "/api/e2e-tests/runs/lead-" + str(job.id)]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)
                self.assertEqual(self.freelancer_client.get(path).status_code, 403)
                self.assertEqual(self.admin_client.get(path).status_code, 200)
