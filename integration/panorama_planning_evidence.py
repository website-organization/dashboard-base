import copy
from unittest.mock import patch

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.panorama_planning_evidence import panorama_planning_evidence
from app.panorama_quality_output import panorama_output_policy
from app.panorama_quality_readings import panorama_quality_policy
from app.source_panorama_quality import prepare_panorama_quality
from integration import panorama_authentic_selection
from integration.panorama_quality import PanoramaQualityCase
from integration.panorama_variant_fixture import AuthenticPanoramaCase


class PanoramaPlanningEvidenceCases(PanoramaQualityCase):
    def test_planner_receives_actual_own_source_and_output_grades_and_rejects_foreign_changed_or_negative_receipts(self):
        self.prepare()
        with (
            patch("app.panorama_quality_readings.image_quality_call", side_effect=self.reading),
            patch("app.panorama_quality_batch.image_quality_call", side_effect=self.reading),
        ):
            prepare_panorama_quality(self.progress, self.workspace)
        evidence = panorama_planning_evidence(self.customer.id, self.progress.state)
        self.assertEqual(len(evidence), 6)
        self.assertTrue(all(value["source_policy"] == panorama_quality_policy for value in evidence.values()))
        self.assertTrue(
            all(value["output_policy"] == panorama_output_policy and value["output_quality"]["decision"] == "KEEP" for value in evidence.values())
        )
        self.assertTrue(all(len(value["original_readings"]) == 2 for value in evidence.values()))
        for change in ["sha256", "receipt", "source_sha256"]:
            changed = copy.deepcopy(self.progress.state)
            entry = next(item for item in changed["media_library"] if item.get("quality") == "ORIGINAL_PROJECTION")
            if change == "receipt":
                entry["panorama_quality"]["assessment_sha256"] = "0" * 64
            else:
                entry[change] = "0" * 64
            with self.subTest(change=change), self.assertRaises((ValueError, MediaUnavailable)):
                panorama_planning_evidence(self.customer.id, changed)
        with self.assertRaises((ValueError, MediaUnavailable)):
            panorama_planning_evidence("other-customer", self.progress.state)
        row = database.session.query(WebsiteImageQuality).filter_by(policy=panorama_output_policy).one()
        row.assessment = {**row.assessment, "quality": {"decision": "RESTORE", "kind": "PHOTO"}}
        database.session.commit()
        with self.assertRaises((ValueError, MediaUnavailable)):
            panorama_planning_evidence(self.customer.id, self.progress.state)


class AuthenticPanoramaPlanningEvidenceCases(AuthenticPanoramaCase):
    def test_genuine_larger_source_and_both_sets_of_readings_remain_explicit_in_the_planning_evidence(self):
        panorama_authentic_selection.AuthenticPanoramaSelectionCases.prepare_selected_cube(self)
        with patch("app.panorama_authentic_selection.panorama_variant_candidates", return_value=[self.proposal]):
            prepare_panorama_quality(self.progress, self.workspace)
        evidence = panorama_planning_evidence(self.customer.id, self.progress.state)
        self.assertEqual(len(evidence), 12)
        for url in self.proposal["source"]["faces"]:
            value = evidence[url]
            self.assertIn("authentic_variant", value["receipt"])
            self.assertEqual(value["original_readings"][0]["decision"], "RESTORE")
            self.assertEqual(value["selected_original_readings"][0]["decision"], "KEEP")
            self.assertEqual(value["output_quality"]["decision"], "KEEP")
            self.assertNotEqual(value["selected_original_sha256"], self.library[url]["source_sha256"])
