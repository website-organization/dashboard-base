import json
from copy import deepcopy
from datetime import UTC, datetime

from sqlalchemy import select

from app.acceptance_report import acceptance_report
from app.database import database
from app.models import Job, JobAttempt, JobLog, WebsiteBuild
from integration.inventory_fixtures import InventoryCase


class JobReportCases(InventoryCase):
    def test_summary_and_lazy_sections_preserve_full_evidence_without_loading_history_into_overview(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        job = Job(kind="BUILD", payload={"build_id": build.id}, status="RUNNING", deduplication_key="own-lazy-report")
        database.session.add(job)
        database.session.flush()
        now = datetime.now(UTC).isoformat()
        report = acceptance_report({})
        current = report["checks"]["formatting"]
        current.update(status="FAILED", evidence={"own_details": "EXPENSIVE_CURRENT_EVIDENCE" * 10000}, checked_at=now)
        current["findings"] = [{"area": "index.html", "evidence": json.dumps({"message": "Current own finding"}), "expected": "Valid source"}]
        old = deepcopy(report["checks"])
        old["formatting"]["evidence"] = {"own_details": "OLDER_ROUND_EVIDENCE"}
        phases = {
            str(index): {
                "label": label,
                "status": "RUNNING" if index == 4 else "PASSED",
                "started_at": now,
                "finished_at": None,
                "actions": [],
                "reused": False,
            }
            for index, label in enumerate(["Erfassung", "Planung", "Umsetzung", "Prüfplan", "Prüfen"])
        }
        build.review = {
            "token": "PRIVATE_REVIEW_TOKEN",
            "acceptance": report,
            "pipeline": {
                "round": 2,
                "phase": 4,
                "status": "RUNNING",
                "rounds": [
                    {"number": 1, "phases": phases, "started_at": now, "finished_at": now, "checks": old},
                    {"number": 2, "phases": phases, "started_at": now},
                ],
            },
        }
        database.session.add(JobAttempt(job_id=job.id, number=1, started_at=datetime.now(UTC), result="RUNNING"))
        database.session.add(JobLog(job_id=job.id, event="OWN_LAZY_LOG"))
        database.session.commit()
        overview = self.get(f"/api/jobs/{job.id}", compact="true")
        self.assertIsNone(overview["acceptance_report"])
        self.assertEqual((overview["attempts"], overview["logs"]), ([], []))
        summary = overview["acceptance_summary"]
        self.assertEqual((summary["round"], summary["failed"], len(summary["rounds"])), (2, 1, 2))
        self.assertLess(len(json.dumps(overview)), 20000)
        self.assertNotIn("EXPENSIVE_CURRENT_EVIDENCE", str(overview))
        self.assertNotIn("PRIVATE_REVIEW_TOKEN", str(overview))
        current_report = self.get(f"/api/jobs/{job.id}/acceptance-report")
        self.assertEqual(current_report["rounds"], [])
        self.assertIn("EXPENSIVE_CURRENT_EVIDENCE", str(current_report))
        historical = self.get(f"/api/jobs/{job.id}/acceptance-report", round="1")
        self.assertEqual([entry["number"] for entry in historical["rounds"]], [1])
        self.assertIn("OLDER_ROUND_EVIDENCE", str(historical))
        self.assertNotIn("EXPENSIVE_CURRENT_EVIDENCE", str(historical))
        activity = self.get(f"/api/jobs/{job.id}/activity")
        self.assertEqual((len(activity["attempts"]), activity["logs"][0]["event"]), (1, "OWN_LAZY_LOG"))
        for path in [f"/api/jobs/{job.id}/activity", f"/api/jobs/{job.id}/acceptance-report"]:
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.freelancer_client.get(path).status_code, 403)
        self.assertEqual(self.admin_client.get(f"/api/jobs/{job.id}?compact=invalid").status_code, 400)
        self.assertEqual(self.admin_client.get(f"/api/jobs/{job.id}/acceptance-report?round=999").status_code, 404)
        self.assertEqual(self.admin_client.get(f"/api/jobs/{job.id}/acceptance-report?round=0").status_code, 400)

    def test_capture_round_loads_before_any_acceptance_checks_exist(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        job = Job(kind="BUILD", payload={"build_id": build.id}, status="RUNNING", deduplication_key="own-capture-report")
        database.session.add(job)
        database.session.commit()
        now = datetime.now(UTC).isoformat()
        phases = {
            str(index): {
                "label": label,
                "status": "RUNNING" if index == 0 else "PENDING",
                "started_at": now if index == 0 else None,
                "finished_at": None,
                "reused": False,
            }
            for index, label in enumerate(["Erfassung", "Planung", "Umsetzung", "Prüfplan", "Prüfung"])
        }
        for initial in [{}, {"acceptance": {}}, {"acceptance": {"plan": None}}]:
            with self.subTest(initial=initial):
                build.review = {
                    **initial,
                    "pipeline": {"round": 1, "phase": 0, "status": "RUNNING", "rounds": [{"number": 1, "started_at": now, "phases": phases}]},
                }
                database.session.commit()
                summary = self.get(f"/api/jobs/{job.id}", compact="true")["acceptance_summary"]
                self.assertEqual(len(summary["rounds"]), 1)
                report = self.get(f"/api/jobs/{job.id}/acceptance-report", round=1)
                self.assertEqual(len(report["rounds"][0]["phases"]), 5)
                self.assertEqual(report["rounds"][0]["phases"]["0"]["status"], "RUNNING")
                self.assertEqual(len(report["checks"]), 16)
                self.assertTrue(all(check["status"] == "PENDING" for check in report["checks"]))
                self.assertEqual(build.review.get("acceptance"), initial.get("acceptance"))
        self.assertEqual(self.admin_client.get(f"/api/jobs/{job.id}/acceptance-report?round=2").status_code, 404)
