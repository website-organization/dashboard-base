import copy
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import patch

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect

from app.build_progress import BuildProgress
from app.database import database
from app.job_build_progress import job_build_progress, step_counts
from app.job_deferred import JobDeferred
from app.models import WebsiteOriginalView
from app.source_audit_execution import prepare_original_audit
from app.source_audit_receipt import original_audit_receipt
from app.source_audit_reconciliation import reconcile_original_view
from app.source_preservation import SourceFunctionUnavailable
from app.source_rebuild_gate import require_original_rebuild_plan
from app.source_resource_inventory import original_resource_index
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


class OriginalAuditExecutionCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.capture = patch("app.source_capture_archive.capture", None)
        self.capture.start()
        self.addCleanup(self.capture.stop)
        self.build, self.progress, self.requests, self.responses = original_audit_fixture(self)

    def submit(self):
        with self.assertRaises(JobDeferred) as deferred:
            prepare_original_audit(self.progress)
        self.assertEqual(deferred.exception.reason, "SOURCE_AUDIT_PENDING")

    def test_original_view_migration_roundtrip_matches_the_current_database_model(self):
        migration = import_module("migrations.versions.original_views_44")
        WebsiteOriginalView.__table__.drop(bind=database.engine)
        with database.engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            self.assertEqual(compare_metadata(MigrationContext.configure(connection), database.metadata), [])
            migration.downgrade()
            self.assertFalse(inspect(connection).has_table("website_original_views"))
            migration.upgrade()
            self.assertTrue(inspect(connection).has_table("website_original_views"))

    def test_original_file_inventory_includes_every_declared_panorama_face_variant_and_its_provenance(self):
        page = copy.deepcopy(self.progress.state["source"]["pages"][0])
        url = page["url"]
        selected = [url + f"selected-{index}.jpg" for index in range(6)]
        smaller = [url + f"smaller-{index}.jpg" for index in range(6)]
        page["panoramas"] = [
            {
                "skin_images": [{"url": url + "skin.png"}],
                "scenes": [{"url": url + "scene.xml", "faces": selected, "inputs": [{"faces": selected}, {"faces": smaller}]}],
            }
        ]
        index = {entry["url"]: entry for entry in original_resource_index({"pages": [page]})}
        self.assertEqual(set(index) - {url}, {url + "skin.png", url + "scene.xml", *selected, *smaller})
        self.assertEqual(index[smaller[5]]["references"], {"0": {"panorama_input": [{"tour": 0, "scene": 0, "input": 1, "face": 5}]}})
        page["media"] = [{"kind": "img", "url": url + "image.asp?id=1&size=1"}]
        page["links"] = [{"url": url + name} for name in ["image.asp?id=1&size=3", "diagram.jpg", "contact"]]
        index = {entry["url"]: entry for entry in original_resource_index({"pages": [page]})}
        self.assertEqual(index[url + "image.asp?id=1&size=3"]["references"], {"0": {"linked_image": [0]}})
        self.assertEqual(index[url + "diagram.jpg"]["references"], {"0": {"linked_image": [1]}})
        self.assertNotIn(url + "contact", index)

    def test_automatic_original_browser_submission_and_durable_resume_do_not_approve_generation(self):
        self.submit()
        identifier = self.progress.state["original_audit"]["current"]["id"]
        restarted = BuildProgress({"build_id": self.build.id})
        with self.assertRaises(JobDeferred):
            prepare_original_audit(restarted)
        self.assertEqual(restarted.state["original_audit"]["current"]["id"], identifier)
        proof = original_audit_proof(restarted, self.responses)
        publish_original_audit_proof(restarted, self.responses, proof)
        audit = prepare_original_audit(restarted)
        self.assertTrue(audit["complete"])
        self.assertFalse(audit["original_inventory_approved"])
        self.assertEqual(restarted.state["build_steps"]["original_verification"]["status"], "PASSED")
        self.assertEqual(database.session.query(WebsiteOriginalView).count(), 2)
        self.assertEqual(step_counts(restarted.state)["original_verification"], (1, 1, "Originalseiten auf Desktop und Mobil gerendert"))
        self.assertFalse((self.requests / (identifier + ".json")).exists())
        self.assertFalse((self.requests / (audit["id"] + ".original")).exists())
        self.assertEqual(prepare_original_audit(BuildProgress({"build_id": self.build.id})), audit)
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Nachbauplan"):
            require_original_rebuild_plan(restarted)
        steps = job_build_progress(SimpleNamespace(status="FAILED", last_error="SourceFunctionUnavailable"), self.build)["steps"]
        self.assertEqual(next(step for step in steps if step["id"] == "rebuild_plan")["status"], "BLOCKED")
        database.session.query(WebsiteOriginalView).filter_by(width=390).delete()
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Mobilansicht"):
            prepare_original_audit(BuildProgress({"build_id": self.build.id}))

    def test_original_browser_rejects_foreign_source_missing_view_and_changed_actual_screenshot(self):
        self.submit()
        audit = self.progress.state["original_audit"]
        proof = original_audit_proof(self.progress, self.responses)

        def receive(value):
            return original_audit_receipt(
                value,
                audit["current"],
                self.build.id,
                audit["source_sha256"],
                audit["archive"],
                self.progress.state["source"]["pages"][0],
                self.responses,
            )

        changed = {**proof, "source_sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "Originalbestand"):
            receive(changed)
        with self.assertRaisesRegex(ValueError, "vollständigen Ansichten"):
            receive({**proof, "views": proof["views"][:1]})
        (self.responses / proof["views"][0]["screenshot"]["file"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Größe"):
            receive(proof)

    def test_original_reconciliation_records_javascript_content_controls_and_unknown_resources_as_gaps(self):
        self.submit()
        proof = original_audit_proof(self.progress, self.responses)
        view = copy.deepcopy(proof["views"][0])
        view["document"]["texts"] = ["Dynamische neue Produktinformation"]
        view["document"]["links"].append({"url": "https://original.example.invalid/generated.html", "text": "Weitere Anwendung"})
        view["document"]["controls"] = [{"tag": "button", "attributes": {"onclick": "openPanorama()"}, "text": "Panorama"}]
        view["requests"].append(
            {"url": "https://original.example.invalid/extra.js", "method": "GET", "resource_type": "script", "status": "MISSING", "sha256": None}
        )
        findings = reconcile_original_view(self.progress.state["source"]["pages"][0], view)
        self.assertEqual(
            {entry["kind"] for entry in findings},
            {
                "CAPTURED_TEXT_NOT_RENDERED",
                "RENDERED_TEXT_NOT_CAPTURED",
                "RENDERED_LINK_NOT_CAPTURED",
                "RENDERED_CONTROL_NOT_CAPTURED",
                "RESOURCE_MISSING",
            },
        )
