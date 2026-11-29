from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.acceptance_report import acceptance_report
from app.build_artifact_layout import build_artifact_directory
from app.database import database
from app.job_cleanup import cleanup_cancelled_jobs
from app.models import Job, JobLog, JobReport, WebsiteBuild
from integration.inventory_fixtures import InventoryCase


class JobHistoryReportCases(InventoryCase):
    def history_fixture(self, report=True):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        now = datetime.now(UTC)
        started = (now - timedelta(minutes=5)).isoformat()
        if report:
            checks = acceptance_report({})
            checks["checks"]["lint"].update(
                status="FAILED", findings=[{"area": "index.html", "evidence": '{"message":"Own archived finding"}', "expected": "Valid source"}]
            )
            phases = {
                str(index): {
                    "identity": "PRIVATE_FILE_REFERENCE",
                    "label": label,
                    "status": "RUNNING" if index == 4 else "PASSED",
                    "started_at": started,
                    "finished_at": None if index == 4 else now.isoformat(),
                    "reused": False,
                    "actions": [
                        {"name": "own-action", "status": "COMPLETED", "started_at": started, "finished_at": now.isoformat(), "reused": False}
                    ],
                }
                for index, label in enumerate(["Erfassung", "Planung", "Umsetzung", "Prüfplan", "Prüfung"])
            }
            build.review = {
                "token": "PRIVATE_FULL_STATE",
                "acceptance": checks,
                "pipeline": {
                    "round": 2,
                    "phase": 4,
                    "status": "RUNNING",
                    "rounds": [
                        {"number": 1, "started_at": started, "finished_at": now.isoformat(), "phases": phases},
                        {"number": 2, "started_at": started, "phases": phases},
                    ],
                },
            }
        job = Job(
            kind="BUILD",
            payload={"build_id": build.id},
            deduplication_key="archive-build",
            status="CANCELLED",
            last_error="MANUAL_CANCEL",
            data_cleaned=False,
            finished_at=now,
        )
        database.session.add(job)
        database.session.commit()
        return build, job

    def test_cleanup_preserves_all_rounds_phases_actions_and_findings_in_history(self):
        build, job = self.history_fixture()
        directory = build_artifact_directory(build.id)
        cleanup_cancelled_jobs()
        self.assertFalse(directory.exists())
        self.assertEqual(database.session.query(JobReport).count(), 1)
        details = self.get(f"/api/jobs/{job.id}", compact="true")
        self.assertEqual(len(details["acceptance_summary"]["rounds"]), 2)
        self.assertEqual(details["acceptance_summary"]["rounds"][-1]["status"], "BLOCKED")
        for number in [1, 2]:
            report = self.get(f"/api/jobs/{job.id}/acceptance-report", round=number)
            phases = report["rounds"][0]["phases"]
            self.assertEqual(len(phases), 5)
            self.assertIsNotNone(phases["0"]["started_at"])
            self.assertEqual(phases["0"]["actions"][0]["name"], "own-action")
            self.assertNotIn("PRIVATE_FULL_STATE", str(report))
            self.assertNotIn("PRIVATE_FILE_REFERENCE", str(report))
        report = self.get(f"/api/jobs/{job.id}/acceptance-report", round=2)
        lint = next(entry for entry in report["checks"] if entry["id"] == "lint")
        self.assertIn("Own archived finding", str(lint["findings"]))
        self.assertEqual(report["rounds"][0]["phases"]["4"]["status"], "BLOCKED")
        self.assertFalse(directory.exists())
        self.assertEqual(self.admin_client.get(f"/api/jobs/{job.id}/acceptance-report?round=3").status_code, 404)

    def test_old_cleaned_reports_use_only_logged_starts_and_never_invent_phase_timings(self):
        build, job = self.history_fixture(report=False)
        for index in range(2):
            database.session.add(
                JobLog(job_id=job.id, event="BUILD:PIPELINE_ROUND_STARTED", created_at=datetime.now(UTC) - timedelta(minutes=2 - index))
            )
        database.session.commit()
        cleanup_cancelled_jobs()
        self.assertEqual(database.session.query(JobReport).count(), 0)
        summary = self.get(f"/api/jobs/{job.id}", compact="true")["acceptance_summary"]
        self.assertEqual(len(summary["rounds"]), 2)
        self.assertTrue(all(entry["status"] == "UNKNOWN" for entry in summary["rounds"]))
        report = self.get(f"/api/jobs/{job.id}/acceptance-report", round=1)
        self.assertEqual(len(report["rounds"][0]["phases"]), 5)
        for phase in report["rounds"][0]["phases"].values():
            self.assertEqual(phase["status"], "UNKNOWN")
            self.assertIsNone(phase["started_at"])
            self.assertIsNone(phase["finished_at"])
        self.assertFalse(build_artifact_directory(build.id, create=False).exists())
