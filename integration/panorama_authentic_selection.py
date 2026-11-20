import copy
from unittest.mock import patch

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.original_evidence import original_panorama_quality
from app.panorama_authentic_reference import original_panorama_reference
from app.panorama_authentic_selection import authentic_panorama_variants
from app.panorama_quality_assets import apply_panorama_quality
from app.panorama_quality_batch import audit_panorama_outputs
from app.panorama_quality_output import panorama_output, panorama_output_receipt
from app.panorama_quality_readings import panorama_quality_policy, panorama_readings, source_panorama_assessment
from app.source_function_inventory import inventory_digest
from app.source_panorama_quality import prepare_panorama_quality
from integration.panorama_variant_fixture import AuthenticPanoramaCase


class AuthenticPanoramaSelectionCases(AuthenticPanoramaCase):
    def test_only_verified_genuine_larger_capture_can_resolve_unclear_technical_originals_without_synthetic_generation(self):
        self.prepare_variant()
        self.prepare_variant_media()
        for url in self.proposal["source"]["faces"]:
            row = database.session.get(WebsiteImageQuality, (self.customer.id, self.library[url]["source_sha256"], panorama_quality_policy))
            readings = [{"decision": "AUTHENTIC_REQUIRED", "kind": "TECHNICAL"} for _ in range(2)]
            row.assessment = {**row.assessment, "readings": readings}
            row.sha256 = inventory_digest(row.assessment)
        database.session.commit()
        with (
            patch("app.panorama_authentic_selection.panorama_variant_candidates", return_value=[self.proposal]),
            patch("app.panorama_variant_assessment.image_quality_call", side_effect=self.read_variant),
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.keep_output),
            patch("app.image_quality_cache.restore_source_image") as restore,
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        restore.assert_not_called()
        self.assertEqual(self.progress.state["panorama_quality"]["ready"], 12)
        first = next(value for value in self.progress.state["media_library"] if value["url"] == self.proposal["source"]["faces"][0])
        self.assertIn("authentic_variant", first["panorama_quality"])

    def test_initial_quality_preparation_automatically_uses_the_approved_complete_authentic_cube_before_generation(self):
        self.prepare_variant()
        self.prepare_variant_media()
        with (
            patch("app.panorama_authentic_selection.panorama_variant_candidates", return_value=[self.proposal]),
            patch("app.panorama_variant_assessment.image_quality_call", side_effect=self.read_variant),
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.keep_output),
            patch("app.image_quality_cache.restore_source_image") as restore,
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        restore.assert_not_called()
        self.assertEqual(self.progress.state["stage"], "PANO_QUALITY_READY")
        self.assertEqual(self.progress.state["panorama_quality"]["ready"], 12)
        evidence = original_panorama_quality(self.build, self.source["pages"][0], inventory_digest(self.source))
        self.assertEqual(evidence["authentic_variants"][0]["status"], "APPROVED")
        self.assertEqual(evidence["authentic_comparison"]["reviewed"], 6)

    def prepare_selected_cube(self):
        self.prepare_variant()
        self.prepare_variant_media()
        entries, readings = {}, {}
        for url, content in self.contents.items():
            entry = self.library[url]
            size = 100 if url in self.proposal["source"]["faces"] else 200
            original = {"source_sha256": entry["source_sha256"], "source_url": url, "content": content, "size": [size, size]}
            entries[entry["source_sha256"]] = original
            readings[entry["source_sha256"]] = panorama_readings(self.customer.id, original)
        with (
            patch("app.panorama_authentic_selection.panorama_variant_candidates", return_value=[self.proposal]),
            patch("app.panorama_variant_assessment.image_quality_call", side_effect=self.read_variant),
        ):
            selected = authentic_panorama_variants(self.progress, self.customer.id, entries, self.library, readings)
        self.assertEqual(set(selected), set(self.proposal["source"]["faces"]))
        outputs = {}
        for url, value in selected.items():
            outputs[url] = panorama_output(
                self.progress, self.customer.id, value["entry"], value["geometry"], source_panorama_assessment(value["readings"]), value["readings"]
            )
        with patch("app.panorama_quality_batch.image_quality_call", side_effect=self.keep_output):
            audit_panorama_outputs(self.progress, self.customer.id, outputs)
        for url, output in outputs.items():
            receipt = {**panorama_output_receipt(self.customer.id, output["identity"]), "authentic_variant": selected[url]["receipt"]}
            apply_panorama_quality(self.progress, self.workspace, self.library[url], output["metadata"], output["content"], receipt)
        self.scene = self.source["pages"][0]["panoramas"][0]["scenes"][0]

    def test_complete_own_authentic_cube_preserves_original_source_identity_and_uses_proved_larger_independent_reference(self):
        self.prepare_selected_cube()
        library = self.progress.state["media_library"]
        faces, scale = original_panorama_reference(self.customer.id, self.source, self.scene, library)
        self.assertEqual(len(faces), 6)
        self.assertEqual({image.size for image in faces}, {(200, 200)})
        self.assertEqual(scale, 1.25)
        self.assertNotIn("response", self.progress.state)
        selected = [entry for entry in library if entry["url"] in self.scene["faces"]]
        self.assertEqual({entry["width"] for entry in selected}, {160})
        self.assertTrue(all(entry["source_sha256"] == self.library[entry["url"]]["source_sha256"] for entry in selected))
        self.assertTrue(all("authentic_variant" in entry["panorama_quality"] for entry in selected))
        legacy = self.source["pages"][0]["panoramas"][0]["scenes"][1]
        self.assertEqual(original_panorama_reference(self.customer.id, {}, legacy, library)[1], legacy["tile_scale"])

    def test_mixed_face_order_other_customer_changed_output_or_wrong_scene_never_select_a_larger_reference(self):
        self.prepare_selected_cube()
        library = self.progress.state["media_library"]
        for failure in ["face", "output", "scene", "customer"]:
            changed = copy.deepcopy(library)
            entry = next(value for value in changed if value["url"] == self.scene["faces"][0])
            scene, customer = self.scene, self.customer.id
            if failure == "face":
                entry["panorama_quality"]["authentic_variant"]["face"] = True
            elif failure == "output":
                entry["sha256"] = "0" * 64
            elif failure == "scene":
                scene = {**scene, "tile_scale": 1.5}
            else:
                customer = "other-customer"
            with self.subTest(failure=failure), self.assertRaises(MediaUnavailable):
                original_panorama_reference(customer, self.source, scene, changed)
