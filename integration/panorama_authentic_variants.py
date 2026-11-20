import copy
from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.panorama_variant_assessment import assess_panorama_variant, panorama_variant_policy
from app.panorama_variant_identity import panorama_variant_identity
from app.source_function_inventory import inventory_digest
from integration.panorama_variant_fixture import AuthenticPanoramaCase


class AuthenticPanoramaVariantCases(AuthenticPanoramaCase):
    def test_batched_independent_full_cube_comparisons_survive_own_sql_resume_without_repeated_models(self):
        self.prepare_variant()
        with patch("app.panorama_variant_assessment.image_quality_call", side_effect=self.read_variant) as audit:
            receipt = assess_panorama_variant(self.progress, self.customer.id, self.identity, self.contents)
            self.assertEqual(receipt["status"], "APPROVED")
            self.assertEqual(audit.call_count, 4)
            self.assertEqual(self.progress.state["panorama_variant_assessment"]["reviewed"], 6)
            fresh = BuildProgress(self.payload)
            self.assertEqual(assess_panorama_variant(fresh, self.customer.id, self.identity, self.contents), receipt)
            self.assertEqual(audit.call_count, 4)
        row = database.session.query(WebsiteImageQuality).filter_by(policy=panorama_variant_policy).one()
        self.assertEqual(row.sha256, inventory_digest(row.assessment))

    def test_interrupted_comparison_reuses_each_already_saved_face_reading(self):
        self.prepare_variant()
        calls = []

        def interrupt(images, prompt, schema):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError("Own interrupted cube comparison")
            return self.read_variant(images, prompt, schema)

        with patch("app.panorama_variant_assessment.image_quality_call", side_effect=interrupt), self.assertRaisesRegex(RuntimeError, "Own"):
            assess_panorama_variant(self.progress, self.customer.id, self.identity, self.contents)
        row = database.session.query(WebsiteImageQuality).filter_by(policy=panorama_variant_policy).one()
        self.assertEqual(sum(map(len, row.assessment["readings"].values())), 3)
        with patch("app.panorama_variant_assessment.image_quality_call", side_effect=self.read_variant) as audit:
            result = assess_panorama_variant(BuildProgress(self.payload), self.customer.id, self.identity, self.contents)
        self.assertEqual((result["status"], audit.call_count), ("APPROVED", 3))

    def test_uncertain_content_cannot_be_overruled_by_matching_geometry_or_a_changed_saved_status(self):
        self.prepare_variant()

        def uncertain(images, prompt, schema):
            value = self.read_variant(images, prompt, schema)
            if "2" in value["faces"]:
                value["faces"]["2"]["uncertain"] = True
            return value

        with patch("app.panorama_variant_assessment.image_quality_call", side_effect=uncertain):
            result = assess_panorama_variant(self.progress, self.customer.id, self.identity, self.contents)
        self.assertEqual(result["status"], "BLOCKED")
        row = database.session.query(WebsiteImageQuality).filter_by(policy=panorama_variant_policy).one()
        row.assessment = {**row.assessment, "status": "APPROVED"}
        row.sha256 = inventory_digest(row.assessment)
        database.session.commit()
        with patch("app.panorama_variant_assessment.image_quality_call") as audit, self.assertRaises(MediaUnavailable):
            assess_panorama_variant(self.progress, self.customer.id, self.identity, self.contents)
        audit.assert_not_called()

    def test_other_customers_changed_originals_and_undeclared_geometry_cannot_supply_a_variant_receipt(self):
        self.prepare_variant()
        with self.assertRaises(MediaUnavailable):
            panorama_variant_identity("other-customer", self.source, self.proposal, self.library)
        proposal = copy.deepcopy(self.proposal)
        proposal["candidate"]["scale"] = 1.1
        with self.assertRaises(MediaUnavailable):
            panorama_variant_identity(self.customer.id, self.source, proposal, self.library)
        contents = dict(self.contents)
        contents[next(iter(contents))] = b"changed original"
        with patch("app.panorama_variant_assessment.image_quality_call") as audit, self.assertRaises(MediaUnavailable):
            assess_panorama_variant(self.progress, self.customer.id, self.identity, contents)
        audit.assert_not_called()
