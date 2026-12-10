import hashlib
import json
import shutil
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import select

from app.build_artifact_layout import build_artifact_directory
from app.database import database
from app.job_acceptance_report import job_acceptance_report
from app.job_phase_pages import phase_pages
from app.models import Job, JobReport, WebsiteBuild
from app.phase_state_files import PhaseStateFiles
from app.source_function_inventory import inventory_digest
from app.test_cases.source_fixtures import source_page
from app.website_pipeline_state import initial_pipeline, pipeline_phase
from integration.inventory_fixtures import InventoryCase


class JobPhasePerformanceCases(InventoryCase):
    def setUp(self):
        super().setUp()
        customer = self.customer(1, ordered=False)
        self.build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        self.build.commit_sha, self.build.status = None, "SOURCE_CAPTURE"
        self.job = Job(kind="BUILD", payload={"build_id": self.build.id}, status="RUNNING", deduplication_key="own-phase-performance")
        database.session.add(self.job)
        progress = SimpleNamespace(state={"independent_website": True, "pipeline": initial_pipeline(6)})
        progress.save = lambda stage, **values: progress.state.update(values, stage=stage)
        pipeline_phase(progress, 0)
        self.state = progress.state
        pages = [
            source_page(f"<title>Seite {index}</title><p>Inhalt {index}</p>", f"https://own.example.invalid/page-{index}") for index in range(40)
        ]
        self.state["source"] = {"source_url": pages[0]["url"], "pages": pages, "capture_pending": []}
        self.state["original_audit"] = {"pages": {"0": {"interaction_complete": True}}}

    def test_phase_details_preserve_report_and_progress_without_reading_private_runtime_payloads(self):
        payload = "own-private-runtime-" * 2000
        self.state["source"]["pages"][0]["scripts"] = [{"url": "https://own.example.invalid/script.js", "text": payload}]
        self.state["pipeline"]["rounds"][0]["phases"]["0"]["reason"] = json.dumps(
            {"active_phase_data": "Dokumentierter Befund" * 700, "source_page_goals": "Lesbarer Modelltext"}
        )
        self.state.update(
            source_page_goals={
                str(index): {"url": page["url"], "status": "DEFERRED", "step": 2, "state": {"runtime_only": payload}}
                for index, page in enumerate(self.state["source"]["pages"])
            },
            source_document_goals={"shared": {"state": {"runtime_only": payload}}},
            active_phase_data={"values": {"runtime_only": payload}},
        )
        self.build.review = self.state
        database.session.commit()
        expected = job_acceptance_report(self.build, self.state, 1, current_only=True, phase_index=0)
        forbidden = hashlib.sha256(payload.encode()).hexdigest()
        read = PhaseStateFiles.read

        def guarded_read(storage, reference):
            self.assertNotEqual(reference["sha256"], forbidden)
            return read(storage, reference)

        with patch.object(PhaseStateFiles, "read", guarded_read):
            actual = self.get(f"/api/jobs/{self.job.id}/acceptance-report", round=1, phase=0)
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual["rounds"][0]["work_pages"]["0"]), 40)

    def test_capture_listing_hashes_shared_inventory_once_instead_of_once_per_page(self):
        self.state["original_capture_reconciliation"] = {
            "source_sha256": inventory_digest(self.state["source"]),
            "audit_sha256": inventory_digest(self.state["original_audit"]),
            "resolutions": {},
        }
        with patch("app.job_capture_findings.inventory_digest", wraps=inventory_digest) as digest:
            pages = phase_pages(self.build, self.state, 1, 0)
        self.assertEqual(len(pages), 40)
        self.assertEqual(digest.call_count, 2)
        self.assertTrue(pages[0]["ready"])

    def test_incomplete_capture_with_repeated_redirect_destinations_still_opens_all_details(self):
        original = self.state["source"]["pages"][0]
        alias = deepcopy(original)
        alias["aliases"] = [original["url"], "https://own.example.invalid/alias"]
        self.state["source"]["pages"].insert(1, alias)
        self.build.review = self.state
        database.session.commit()
        report = self.get(f"/api/jobs/{self.job.id}/acceptance-report", round=1, phase=0)
        pages = report["rounds"][0]["work_pages"]["0"]
        self.assertEqual(len(pages), 41)
        self.assertEqual(pages[0]["path"], pages[1]["path"])

    def test_cleaned_phase_details_use_the_complete_archived_report(self):
        self.build.review = self.state
        database.session.commit()
        expected = job_acceptance_report(self.build, self.state, 1, current_only=True, phase_index=0)
        database.session.add(JobReport(build_id=self.build.id, summary={}, report=expected))
        database.session.commit()
        shutil.rmtree(build_artifact_directory(self.build.id, create=False))
        actual = self.get(f"/api/jobs/{self.job.id}/acceptance-report", round=1, phase=0)
        self.assertEqual(actual, expected)

    def test_capture_opens_with_summaries_and_loads_only_the_expanded_page_contents(self):
        for index, page in enumerate(self.state["source"]["pages"]):
            page["media"] = [{"url": f"https://own.example.invalid/photo-{index}.png"}]
        self.build.review = self.state
        database.session.commit()
        path = f"/api/jobs/{self.job.id}/acceptance-report"
        overview = self.get(path, round=1, phase=0, capture_summary="true")
        pages = overview["rounds"][0]["work_pages"]["0"]
        self.assertEqual(len(pages), 40)
        self.assertTrue(all(not page["files"] and not page["details"] and not page["findings"] for page in pages))
        self.assertNotIn("photo-0.png", json.dumps(overview))
        selected = self.get(path, round=1, phase=0, capture_page=1)["rounds"][0]["work_pages"]["0"]
        self.assertEqual([page["key"] for page in selected], ["1"])
        self.assertTrue(selected[0]["details"])
        self.assertEqual(selected[0]["files"], ["https://own.example.invalid/photo-1.png"])
        for query in ("phase=2&capture_summary=true", "phase=0&capture_page=512", "phase=0&capture_page=-1", "phase=0&capture_summary=invalid"):
            self.assertEqual(self.admin_client.get(path + "?" + query).status_code, 400)
        self.assertEqual(self.admin_client.get(path + "?phase=0&capture_page=99").status_code, 404)

    def test_capture_progress_changes_overview_revision_without_new_pipeline_actions(self):
        versions = []
        for revision in ("first-capture", "second-capture"):
            self.state["source_capture_progress"] = {"revision": revision, "total": 40, "completed": 0}
            self.build.review = self.state
            database.session.commit()
            versions.append(self.get(f"/api/jobs/{self.job.id}", compact="true")["acceptance_summary"]["version"])
        self.assertNotEqual(*versions)

    def test_capture_reports_every_discovered_url_including_waiting_and_reading_pages(self):
        self.state["source_page_goals"] = {
            str(index): {"url": page["url"], "status": "RUNNING", "step": 1} for index, page in enumerate(self.state["source"]["pages"])
        }
        for index in range(3):
            self.state["source_page_goals"][f"pending-{index}"] = {
                "url": f"https://own.example.invalid/pending-{index}",
                "status": "WAITING" if index < 2 else "RUNNING",
                "step": 0,
            }
        self.build.review = self.state
        database.session.commit()
        for query in ({"capture_summary": "true"}, {"capture_page": 1}, {}):
            report = self.get(f"/api/jobs/{self.job.id}/acceptance-report", round=1, phase=0, **query)
            self.assertEqual(report["rounds"][0]["capture_progress"], {"discovered_urls": 43, "waiting_urls": 2})
