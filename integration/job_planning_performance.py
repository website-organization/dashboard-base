import hashlib
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import select

from app.build_artifact_records import save_artifact_record
from app.database import database
from app.job_acceptance_report import job_acceptance_report
from app.models import Job, WebsiteBuild
from app.phase_state_files import PhaseStateFiles
from app.source_function_inventory import inventory_digest
from app.website_pipeline_state import initial_pipeline, pipeline_phase
from integration.inventory_fixtures import InventoryCase


class JobPlanningPerformanceCases(InventoryCase):
    def test_planning_details_preserve_report_without_loading_unrelated_capture_or_working_payloads(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        build.commit_sha, build.status = None, "WEBSITE_MAPPING"
        job = Job(kind="BUILD", payload={"build_id": build.id}, status="RUNNING", deduplication_key="own-planning-performance")
        database.session.add(job)
        progress = SimpleNamespace(state={"independent_website": True, "pipeline": initial_pipeline(6)})
        progress.save = lambda stage, **values: progress.state.update(stage=stage, **values)
        pipeline_phase(progress, 6)
        payload = "own-unrelated-capture-and-working-code-" * 2000
        state = progress.state
        page = {"id": "start", "title": "Own start", "path": "index.html", "purpose": "Own purpose"}
        design = {"round": 1, "status": "COMPLETED", "data": {"pages": [page], "overall_effect": "Own design"}}
        mapping = {
            "round": 1,
            "status": "RUNNING",
            "assignment_policy": 2,
            "element_total": 8,
            "batch_size": 8,
            "completed_batches": [],
            "data": {"elements": {}, "functions": []},
        }
        catalogue = {"items": []}
        mapping["catalogue_sha256"] = inventory_digest(catalogue)
        save_artifact_record("catalogues", build.id, catalogue_sha256=mapping["catalogue_sha256"], catalogue=catalogue)
        state.update(
            website_planning={"DESIGN": design, "MAPPING": mapping},
            website_planning_materials={"value": {"original_resource_texts": payload}},
            source={"source_url": "https://own.example.invalid/", "pages": [{"scripts": [{"text": payload}]}]},
            response={"files": [{"path": "own-code.tsx", "content": payload}]},
            source_page_goals={"own": {"state": {"runtime_only": payload}}},
            phase_results={
                "1": {
                    "0": {"data": {"state": {"source": {"private": payload}}}},
                    "5": {"data": {"state": {"website_planning": {"DESIGN": design}, "materials": payload}}},
                    "6": {"data": {"state": {"website_planning": {"MAPPING": mapping}, "materials": payload}}},
                }
            },
        )
        build.review = state
        database.session.commit()
        forbidden = hashlib.sha256(payload.encode()).hexdigest()
        read = PhaseStateFiles.read

        def guarded_read(storage, reference):
            self.assertNotEqual(reference["sha256"], forbidden)
            return read(storage, reference)

        for fallback in (False, True):
            if fallback:
                state.pop("website_planning")
                build.review = state
                database.session.commit()
            for phase in (5, 6):
                expected = job_acceptance_report(build, deepcopy(state), 1, current_only=True, phase_index=phase)
                with (
                    patch.object(PhaseStateFiles, "read", guarded_read),
                    patch("app.build_artifact_files.fcntl.flock", side_effect=AssertionError("Bericht wartet auf die Schreibsperre")),
                ):
                    actual = self.get(f"/api/jobs/{job.id}/acceptance-report", round=1, phase=phase)
                self.assertEqual(actual, expected)
