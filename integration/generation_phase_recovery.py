import hashlib
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from app.assessment_document_bundle import AssessmentDocumentBundle
from app.assessment_image_catalogue import bind_image_catalogue
from app.media_formats import verified_image
from app.source_function_inventory import inventory_digest
from app.source_image_server import SourceImageReader
from app.source_resource_inventory import original_resource_index
from app.source_resource_preparation import prepare_source_resources
from app.test_cases.source_fixtures import source_page
from app.website_capture_findings import capture_findings
from app.website_design_images import design_visual_inputs
from app.website_original_failure import classify_original_failures


class GenerationPhaseRecoveryCases(TestCase):
    def test_intent_capture_limits_are_documented_while_unknown_limits_remain_open(self):
        limitations = ["FUNCTION_INTENT_ONLY", "NO_ORIGINAL_EXECUTION_PROOF", "OWN_UNKNOWN_LIMIT"]
        findings = capture_findings({"original_audit": {"limitations": limitations}})
        self.assertEqual([entry["status"] for entry in findings], ["DOCUMENTED", "DOCUMENTED", "OPEN"])
        self.assertTrue(all(entry.get("classification") == "CAPTURE_LIMITATION" for entry in findings[:2]))

    def test_mpo_jpeg_references_keep_original_bytes_and_all_frames(self):
        content = BytesIO()
        Image.new("RGB", (40, 30), "red").save(content, format="MPO", save_all=True, append_images=[Image.new("RGB", (40, 30), "blue")])
        original = content.getvalue()
        extension, mime, verified = verified_image(original)
        self.assertEqual((extension, mime, verified), (".jpg", "image/jpeg", original))
        with Image.open(BytesIO(verified)) as image:
            self.assertEqual((image.format, image.n_frames), ("MPO", 2))

    def test_design_keeps_every_unique_original_without_duplicate_lossless_contact_sheets(self):
        content = BytesIO()
        Image.new("RGB", (40, 30), "green").save(content, format="JPEG")
        original = content.getvalue()
        rows = [
            SimpleNamespace(
                url=f"https://own.example.invalid/{index}.jpg",
                content_type="image/jpeg",
                content=original,
                sha256=hashlib.sha256(original).hexdigest(),
                size=len(original),
                resource_key=str(index),
            )
            for index in range(2)
        ]
        progress = SimpleNamespace(build_id=1, state={"source": {"pages": []}})
        with (
            patch("app.website_design_images.artifact_records", side_effect=lambda kind, *args, **kwargs: rows if kind == "resources" else []),
            patch("app.website_design_images.rebuild_visual_metadata", return_value={}),
            patch("app.website_design_images.stored_model_frame_visuals", return_value={}),
        ):
            context, images = design_visual_inputs(progress)
            with TemporaryDirectory() as directory:
                bundle = AssessmentDocumentBundle(Path(directory), context)
                bind_image_catalogue(bundle, images)
                reader = SourceImageReader(bundle.manifest_path)
                listing = reader.catalogue.listing({})
                self.assertEqual(listing["total"], 1)
                self.assertEqual(len(listing["images"][0]["origins"]), 2)
                self.assertEqual(reader.catalogue.content(listing["images"][0]), original)

    def test_repeated_unavailable_resource_does_not_leave_coverage_false_after_temporary_save(self):
        source = {"source_url": "https://own.example.invalid/", "pages": [source_page("<p>Own source</p>")]}
        digest = inventory_digest(source)
        index = original_resource_index(source)
        responses = {
            entry["url"]: {
                "url": entry["url"],
                "status": "UNAVAILABLE",
                "http_status": 503,
                "reason": "Own saved unavailable response",
                "checked_at": "2026-01-01T00:00:00+00:00",
            }
            for entry in index
        }
        state = {
            "policy": 1,
            "source_sha256": digest,
            "index": index,
            "responses": responses,
            "coverage_complete": True,
            "original_inventory_approved": False,
            "resume_stage": "SOURCE_READY",
            "unavailable": [entry["id"] for entry in index],
        }
        progress = SimpleNamespace(
            build_id=1,
            state={"source": source, "original_snapshot": {"source_sha256": digest}, "original_resources": deepcopy(state)},
            verify=lambda **kwargs: None,
        )
        progress.save = lambda stage, **values: progress.state.update(deepcopy(values), stage=stage)
        result = [{key: value for key, value in entry.items() if key != "checked_at"} for entry in responses.values()]
        with (
            TemporaryDirectory() as directory,
            patch("app.source_resource_preparation.reuse_static_original_resources"),
            patch("app.source_resource_preparation.captured_original_resources", return_value={}),
            patch("app.source_resource_preparation.collect_public_resources", return_value=result),
        ):
            prepared = prepare_source_resources(progress, directory)
        self.assertTrue(prepared["coverage_complete"])
        self.assertTrue(progress.state["original_resources"]["coverage_complete"])

    def test_runtime_resource_failure_is_classified_only_with_bound_function_and_evidence(self):
        finding = {"id": "own-resource", "path": "original_audit/pages/0", "kind": "RESOURCE_BLOCKED", "status": "OPEN"}
        function = {"id": "own-map", "source_page": 0}
        progress = SimpleNamespace(build_id=1, context={"round": 1}, state={"original_audit": {}})
        progress.save = lambda stage, **values: progress.state.update(values)
        decision = {
            "findings": [
                {
                    "id": "own-resource",
                    "is_original_execution_failure": False,
                    "intent_is_clear": True,
                    "function_ids": ["own-map"],
                    "intended_behavior": "Show the declared location map",
                    "evidence": "Saved map configuration and source iframe URL",
                }
            ]
        }
        with (
            patch("app.website_original_failure.assess_source_functions", return_value=decision) as assessment,
            patch("app.website_original_failure.build_phase_instructions", return_value="Own isolated phase rules"),
        ):
            classified = classify_original_failures(progress, {"source": {"pages": [{}]}, "functions": [function]}, [finding])
        assessment.assert_called_once()
        self.assertEqual(classified[0]["status"], "DOCUMENTED")
        self.assertEqual(classified[0]["classification"], "RECOGNIZED_ORIGINAL_FUNCTION")
