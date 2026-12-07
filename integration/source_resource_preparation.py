import hashlib
from types import SimpleNamespace
from unittest.mock import patch

from app.build_artifact_records import artifact_records, delete_artifact_records
from app.build_progress import BuildProgress
from app.database import database
from app.job_build_progress import job_build_progress, step_counts
from app.models import Target, WebsiteBuild
from app.source_capture_archive import capture_source_response, configure_source_capture
from app.source_function_inventory import inventory_digest
from app.source_initial_media import prepare_original_inputs
from app.source_resource_preparation import prepare_source_resources
from app.source_resource_process import resource_result
from app.source_resource_storage import store_original_resource_batch
from app.source_snapshot import store_source_snapshot
from app.test_cases.source_fixtures import source_page
from app.website_pipeline_state import pipeline_phase
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class OriginalResourcePreparationCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        customer = approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.url = "https://own-source.example.invalid/"
        database.session.get(Target, customer.target_id).url = self.url
        self.html = b'<p>Original</p><img src="photo.png" alt="Original"><a href="manual.pdf">Manual</a><img src="missing.png" alt="">'
        page = {**source_page(self.html.decode(), self.url), "aliases": [], "document_sha256": hashlib.sha256(self.html).hexdigest()}
        self.source = {"source_url": self.url, "pages": [page]}
        self.archive = self.directory / "initial"
        self.archive.mkdir(mode=0o700)
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(self.archive)
            capture_source_response(self.url, self.url, "text/html", self.html)
        snapshot = store_source_snapshot(self.build.id, self.source, self.archive)
        self.build.review = None
        database.session.commit()
        self.progress = BuildProgress({"build_id": self.build.id})
        self.progress.save("SOURCE_READY", source=self.source, original_snapshot=snapshot)
        self.contents = {self.url + "photo.png": b"original image bytes", self.url + "manual.pdf": b"original PDF bytes"}

    def collect(self, urls, archive):
        self.assertEqual(set(urls), {self.url + name for name in ["photo.png", "manual.pdf", "missing.png"]})
        results = []
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(archive)
            for url in urls:
                if url in self.contents:
                    content = self.contents[url]
                    kind = "application/pdf" if url.endswith(".pdf") else "image/png"
                    capture_source_response(url, url, kind, content)
                    results.append(
                        {
                            "url": url,
                            "status": "CAPTURED",
                            "final_url": url,
                            "sha256": hashlib.sha256(content).hexdigest(),
                            "bytes": len(content),
                            "content_type": kind,
                            "content_disposition": "",
                        }
                    )
                else:
                    results.append({"url": url, "status": "UNAVAILABLE", "http_status": 404, "reason": "Website antwortet mit HTTP 404"})
        self.assertTrue(resource_result({"version": 1, "resources": results}, urls))
        return results

    def test_original_resource_bytes_and_concrete_failures_persist_without_repeating_successful_capture(self):
        with patch("app.source_resource_preparation.collect_public_resources", side_effect=self.collect) as collect:
            result = prepare_source_resources(self.progress, self.directory)
        self.assertEqual(collect.call_count, 1)
        self.assertTrue(result["coverage_complete"])
        self.assertFalse(result["original_inventory_approved"])
        self.assertEqual(len(result["unavailable"]), 1)
        self.assertEqual(step_counts(self.progress.state)["original_resources"], (4, 4, "Dateireferenzen abgeglichen; 1 nicht erreichbar"))
        rows = artifact_records("resources", None)
        self.assertEqual({row.content for row in rows}, {self.html, *self.contents.values()})
        restarted = BuildProgress({"build_id": self.build.id})
        with patch("app.source_resource_preparation.collect_public_resources", side_effect=AssertionError("Duplicate network capture")):
            self.assertEqual(prepare_source_resources(restarted, self.directory), result)
        self.assertEqual(database.session.get(WebsiteBuild, self.build.id).review["source"], self.source)
        self.assertEqual(delete_artifact_records("resources", self.build.id, url=self.url + "photo.png"), 1)
        with self.assertRaisesRegex(ValueError, "persistent"):
            prepare_source_resources(restarted, self.directory)

    def test_resource_batch_rejects_foreign_missing_and_changed_received_provenance(self):
        archive = self.directory / "batch"
        archive.mkdir(mode=0o700)
        results = self.collect([self.url + name for name in ["photo.png", "manual.pdf", "missing.png"]], archive)
        expected = {entry["url"]: entry for entry in results if entry["status"] == "CAPTURED"}
        changed = {**expected, self.url + "foreign.png": expected[self.url + "photo.png"]}
        with self.assertRaisesRegex(ValueError, "fehlt"):
            store_original_resource_batch(self.build.id, inventory_digest(self.source), archive, changed)
        database.session.rollback()
        changed = {url: {**entry, "sha256": "0" * 64} for url, entry in expected.items()}
        with self.assertRaisesRegex(ValueError, "Herkunftsdaten"):
            store_original_resource_batch(self.build.id, inventory_digest(self.source), archive, changed)
        self.assertFalse(resource_result({"version": 1, "resources": results[:-1]}, [entry["url"] for entry in results]))

    def test_original_file_backfill_retains_the_interrupted_generation_stage_and_checkpoint(self):
        self.progress.save("GENERATING", generation_next_page=1)
        with (
            patch("app.source_resource_preparation.collect_public_resources", side_effect=RuntimeError("Interrupted transfer")),
            self.assertRaisesRegex(RuntimeError, "Interrupted"),
        ):
            prepare_source_resources(self.progress, self.directory)
        self.progress = BuildProgress({"build_id": self.build.id})
        self.assertEqual(self.progress.state["stage"], "SOURCE_RESOURCES")
        self.assertEqual(self.progress.state["original_resources"]["resume_stage"], "GENERATING")
        with patch("app.source_resource_preparation.collect_public_resources", side_effect=self.collect):
            original = prepare_source_resources(self.progress, self.directory)
        self.assertEqual((self.progress.state["stage"], self.progress.state["generation_next_page"]), ("GENERATING", 1))
        restarted = BuildProgress({"build_id": self.build.id})
        with patch("app.source_resource_preparation.collect_public_resources", side_effect=AssertionError("Duplicate network capture")):
            self.assertEqual(prepare_source_resources(restarted, self.directory), original)
        self.assertEqual(restarted.state["stage"], "GENERATING")
        pipeline_phase(restarted, 0)
        with (
            patch("app.source_initial_media.prepare_source_resources", side_effect=ValueError("Originalbestand verändert")),
            patch("app.source_initial_media.prepare_missing_umap_backups", side_effect=RuntimeError("Next action interrupted")),
            self.assertRaisesRegex(RuntimeError, "Next action interrupted"),
        ):
            prepare_original_inputs(restarted, SimpleNamespace(root=self.directory))
        state = BuildProgress({"build_id": self.build.id}).state
        actions = {entry["name"]: entry["status"] for entry in state["pipeline"]["rounds"][-1]["phases"]["0"]["actions"]}
        self.assertEqual(actions["original_resources"], "FAILED")
        finding = next(entry for entry in state["round_findings"] if entry["action"] == "original_resources")
        self.assertEqual(finding["feedback"]["issues"][0]["message"], "Originalbestand verändert")
        self.assertEqual(state["generation_next_page"], 1)

    def test_legacy_source_review_shows_the_blocked_resource_step_and_reason(self):
        self.progress.save("SOURCE_REVIEW", source_review_step="original_resources", source_review="Originalbestand verändert")
        job = SimpleNamespace(status="FAILED", last_error="SourceFunctionUnavailable")
        steps = {entry["id"]: entry for entry in job_build_progress(job, self.build)["steps"]}
        self.assertEqual(steps["original_resources"]["status"], "BLOCKED")
        self.assertEqual(steps["original_resources"]["reason"], "Originalbestand verändert")
