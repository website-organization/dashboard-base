import base64
import hashlib
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import select

from app.acceptance_contract import checks
from app.acceptance_correction import schedule_acceptance_correction
from app.acceptance_health import check_acceptance_health
from app.acceptance_preview import record_preview_check
from app.acceptance_report import acceptance_report, finish_check
from app.build_artifact_records import persist_artifact_record, save_artifact_record
from app.build_progress import BuildProgress
from app.database import database
from app.job_acceptance_report import job_acceptance_report
from app.job_action_required import JobActionRequired
from app.media_process import MediaUnavailable
from app.models import Job, WebsiteAsset, WebsiteBuild
from app.preview_requirements import build_review_error
from app.source_function_inventory import inventory_digest
from app.source_image_information import source_information_policy
from app.source_original_information import original_information_materials, prepare_original_information
from app.website_pipeline_state import initial_pipeline
from app.website_preview import check_preview
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class AcceptanceCorrectionCases(IntegrationCase):
    def test_original_information_reuses_bound_capture_without_generating_website_assets(self):
        selected = ready_preview(self)
        url = "https://example.org/own-original.png"
        content = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR5sAAAAASUVORK5CYII=")
        digest = hashlib.sha256(content).hexdigest()
        source = {"pages": [{"media": [{"url": url, "kind": "panorama-content"}]}]}
        facts = {"source_sha256": digest, "kind": "DECORATIVE", "texts": [], "uncertain": False}
        state = {
            "source": source,
            "source_information_policy": source_information_policy,
            "media_library": [{"url": url, "source_information": facts}],
        }
        row = save_artifact_record(
            "resources",
            build_id=selected.build.id,
            source_sha256=inventory_digest(source),
            resource_key=inventory_digest({"url": url, "final_url": url, "sha256": digest}),
            url=url,
            final_url=url,
            content_type="image/png",
            sha256=digest,
            size=len(content),
            content=content,
        )
        persist_artifact_record(row)
        database.session.commit()
        progress = SimpleNamespace(build_id=selected.build.id, state=state, save=lambda stage, **values: state.update(values))
        with patch("app.source_original_information.source_image_information") as reading:
            captured = prepare_original_information(progress)
            reading.assert_not_called()
        self.assertEqual(captured["images"][url], facts)
        self.assertEqual(original_information_materials(progress)[0]["original_information_assessment"], facts)
        self.assertEqual(database.session.query(WebsiteAsset).filter_by(build_id=selected.build.id).count(), 0)
        row.content = b"changed original"
        persist_artifact_record(row)
        database.session.commit()
        with self.assertRaises(MediaUnavailable):
            prepare_original_information(progress)

    def test_health_proof_requires_actual_http_release_and_preserves_valid_cached_result(self):
        selected = ready_preview(self)
        selected.build.review = {**selected.build.review, "pipeline": initial_pipeline()}
        expected = f"{selected.publication['sequence']:012d}-{selected.publication['commit']}"
        result = {
            "status": "PASSED",
            "failures": [],
            "responses": {
                "http": {"status": 301},
                "https_anonymous": {"status": 401},
                "https": {"status": 200, "html": True, "release": expected},
            },
        }
        selected.health.result = result
        database.session.commit()
        with patch("app.acceptance_health.perform_health") as external:
            check_acceptance_health(selected.build, selected.customer, selected.publication)
            external.assert_not_called()
        self.assertEqual(selected.build.review["acceptance"]["checks"]["reachability"]["status"], "PASSED")
        self.assertEqual(selected.build.review["acceptance"]["checks"]["preview_protection"]["status"], "PASSED")
        selected.health.result = {**result, "responses": {**result["responses"], "https": {"status": 200, "html": True, "release": "wrong"}}}
        database.session.commit()
        with patch("app.acceptance_health.perform_health", return_value=selected.health) as external, self.assertRaises(JobActionRequired):
            check_acceptance_health(selected.build, selected.customer, selected.publication)
        external.assert_called_once()
        checks = selected.build.review["acceptance"]["checks"]
        self.assertEqual(checks["publication"]["status"], "FAILED")
        self.assertEqual(checks["reachability"]["status"], "PENDING")
        self.assertEqual(checks["browser"]["status"], "PENDING")
        self.assertIsNotNone(build_review_error(selected.build, selected.publication))

    def test_browser_failure_queues_one_new_version_and_keeps_report_after_database_reload(self):
        selected = ready_preview(self)
        build = selected.build
        report = acceptance_report({})
        for name in checks:
            report = finish_check(report, name, "PASSED", selected.publication)
        report["plan"] = {"complete": False}
        build.review = {**build.review, "acceptance": report, "pipeline": initial_pipeline(), "token": "a" * 32}
        database.session.commit()
        record_preview_check(
            build,
            "browser",
            selected.publication,
            "FAILED",
            "Abgeschnittener Text",
            [{"path": "kontakt.html", "code": "TEXT_CLIPPED", "width": 390}],
        )
        schedule_acceptance_correction({"build_id": build.id})
        database.session.expire_all()
        resumed = BuildProgress({"build_id": build.id})
        self.assertEqual(resumed.state["pipeline"]["round"], 2)
        self.assertEqual(resumed.state["feedback"]["issues"][0]["path"], "kontakt.html")
        self.assertNotEqual(resumed.state["token"], "a" * 32)
        self.assertIsNone(database.session.get(WebsiteBuild, build.id).commit_sha)
        self.assertEqual(selected.customer.preview_status, "PENDING")
        jobs = database.session.scalars(select(Job).where(Job.deduplication_key == f"acceptance-correction:{build.id}:2")).all()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].kind, "BUILD")
        self.assertEqual(resumed.state["acceptance"]["checks"]["formatting"]["status"], "PASSED")
        historical = resumed.state["acceptance"]["history"][0]["checks"]
        self.assertEqual(historical["browser"]["status"], "FAILED")
        self.assertEqual(historical["selective_build"]["status"], "PASSED")
        self.assertEqual(resumed.state["acceptance"]["checks"]["selective_build"]["status"], "PENDING")
        self.assertIsNotNone(build_review_error(build, selected.publication))
        public = job_acceptance_report(build)
        self.assertEqual(public["round"], 1)
        self.assertEqual(public["pipeline_status"], "RUNNING")
        jobs[0].status, jobs[0].last_error = "FAILED", "CodexUnavailable"
        database.session.commit()
        with self.assertRaises(JobActionRequired):
            check_preview({"build_id": build.id})
        self.assertEqual(build.review["pipeline"]["status"], "BLOCKED")
