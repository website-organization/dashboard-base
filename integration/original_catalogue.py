import copy
from unittest.mock import patch

from sqlalchemy import inspect

from app.build_artifact_records import artifact_records, persist_artifact_record, required_artifact
from app.build_progress import BuildProgress
from app.database import database
from app.job_deferred import JobDeferred
from app.original_catalogue_capture import capture_original_catalogue
from app.original_catalogue_items import OriginalCatalogue
from app.original_catalogue_storage import load_original_catalogue, original_catalogue_summary, prepare_original_catalogue
from app.source_audit_execution import prepare_original_audit
from app.source_function_inventory import inventory_digest
from app.source_preservation import SourceFunctionUnavailable
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


class OriginalCatalogueCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        self.build, self.progress, _, self.responses = original_audit_fixture(self)
        with self.assertRaises(JobDeferred):
            prepare_original_audit(self.progress)
        proof = copy.deepcopy(original_audit_proof(self.progress, self.responses))
        for view in proof["views"]:
            view["document"]["texts"].append("Dynamischer Originalinhalt")
            view["document"]["controls"].append({"tag": "button", "attributes": {"onclick": "openTour()"}, "text": "Rundgang"})
        publish_original_audit_proof(self.progress, self.responses, proof)
        prepare_original_audit(self.progress)

    def test_complete_persistent_catalogue_retains_every_origin_and_does_not_approve_the_original_or_generation(self):
        catalogue = prepare_original_catalogue(self.progress)
        self.assertEqual(catalogue["status"], "CAPTURED_NOT_AUDITED")
        self.assertEqual(catalogue["references"], sum(len(item["origins"]) for item in catalogue["items"]))
        dynamic = next(item for item in catalogue["items"] if item["kind"] == "TEXT" and item["source"] == "Dynamischer Originalinhalt")
        self.assertEqual({entry["width"] for entry in dynamic["origins"]}, {1440, 390})
        self.assertTrue(any(item["kind"] == "FINDING" for item in catalogue["items"]))
        resource = next(item for item in catalogue["items"] if item["kind"] == "RESOURCE")
        self.assertEqual(resource["origins"], [{"page": 0, "collection": "resources", "references": {"document": [0]}}])
        self.assertEqual(sum(item["kind"] == "ARCHIVED_RESPONSE" for item in catalogue["items"]), 1)
        resumed = BuildProgress({"build_id": self.build.id})
        self.assertEqual(prepare_original_catalogue(resumed), catalogue)
        self.assertEqual(len(artifact_records("catalogues", None)), 1)
        self.assertFalse(resumed.state["original_audit"]["original_inventory_approved"])
        self.assertNotIn("rebuild_plan", resumed.state)
        self.assertEqual(resumed.state["build_steps"]["original_positions"]["status"], "PASSED")

    def test_missing_resource_provenance_wrong_source_and_changed_archived_file_block_catalogue_creation(self):
        review = copy.deepcopy(self.progress.state)
        review["original_resources"]["index"] = []
        with self.assertRaisesRegex(ValueError, "Herkunft"):
            capture_original_catalogue(review, self.build.id)
        review = copy.deepcopy(self.progress.state)
        review["original_snapshot"]["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Originalstand"):
            capture_original_catalogue(review, self.build.id)
        resource = required_artifact("resources", None)
        original_hash = resource.sha256
        resource.sha256 = "0" * 64
        persist_artifact_record(resource)
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Originaldatei"):
            prepare_original_catalogue(self.progress)
        self.assertEqual(self.progress.state["source_review_step"], "original_positions")
        self.assertEqual(len(artifact_records("catalogues", None)), 0)
        resource = required_artifact("resources", None)
        resource.sha256, resource.content = original_hash, b"changed archived response"
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "Antwortbytes"):
            capture_original_catalogue(self.progress.state, self.build.id)

    def test_saved_catalogue_cannot_be_reused_after_its_evidence_or_payload_changes(self):
        prepare_original_catalogue(self.progress)
        review = copy.deepcopy(self.progress.state)
        review["original_audit"]["limitations"].append("Different evidence")
        with self.assertRaisesRegex(ValueError, "anderen Browser"):
            load_original_catalogue(review, self.build.id)
        row = required_artifact("catalogues", None)
        row.catalogue = {**row.catalogue, "items": []}
        persist_artifact_record(row)
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "verändert"):
            load_original_catalogue(self.progress.state, self.build.id)

    def test_original_artifacts_do_not_create_a_database_table(self):
        self.assertFalse(inspect(database.engine).has_table("website_original_catalogues"))

    def test_legacy_catalogue_without_exact_initial_membership_is_rejected_even_with_matching_saved_hashes(self):
        catalogue = prepare_original_catalogue(self.progress)
        legacy = {**catalogue, "items": [item for item in catalogue["items"] if item["kind"] != "ARCHIVE_INTEGRITY"]}
        row = required_artifact("catalogues", None)
        row.catalogue, row.catalogue_sha256 = legacy, inventory_digest(legacy)
        database.session.commit()
        review = {**self.progress.state, "original_catalogue": original_catalogue_summary(legacy)}
        with self.assertRaisesRegex(ValueError, "aktuellen Integritätsnachweis"):
            load_original_catalogue(review, self.build.id)

    def test_catalogue_enumerates_each_catalogue_state_and_panorama_scene_with_stable_identifiers(self):
        page = copy.deepcopy(self.progress.state["source"]["pages"][0])
        page["catalog_states"] = [{"id": "category-1", "text": ["Product information"], "links": [], "media": []}]
        page["panoramas"] = [{"id": "tour", "scenes": [{"id": "scene-1", "faces": ["one.jpg", "two.jpg"]}]}]
        first, second = OriginalCatalogue(), OriginalCatalogue()
        inventory = {"source_url": page["url"], "pages": [page], "unavailable_pages": [{"url": page["url"] + "gone", "reason": "HTTP 404"}]}
        first.source_inventory(inventory)
        second.source_inventory(copy.deepcopy(inventory))
        first.source_page(page, 0)
        second.source_page(copy.deepcopy(page), 0)
        self.assertEqual(first.result(), second.result())
        scene = next(item for item in first.result()["items"] if item["kind"] == "PANORAMA_SCENE")
        self.assertEqual(scene["source"]["faces"], ["one.jpg", "two.jpg"])
        self.assertEqual(scene["origins"][0]["path"], ["scenes", 0])
        state_text = next(item for item in first.result()["items"] if item["kind"] == "TEXT" and item["source"] == "Product information")
        self.assertEqual(state_text["origins"][0]["path"], ["text", 0])
        unavailable = next(item for item in first.result()["items"] if item["kind"] == "UNAVAILABLE_DOCUMENT")
        self.assertEqual(unavailable["source"]["reason"], "HTTP 404")
