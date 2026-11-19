import copy
import hashlib
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app.database import database
from app.image_quality_cache import selected_image
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.restoration_marking_evidence import validate_marking_preservation
from app.restoration_marking_protocol import marking_regions
from app.source_media_preparation import prepare_source_media
from app.source_preservation import SourceFunctionUnavailable
from integration.portrait_marking_fixtures import PortraitMarkingCase, marking_png


class PortraitMarkingPreservationCases(PortraitMarkingCase):
    def test_actual_original_pixels_and_full_portrait_receipt_survive_sql_cache_reuse_without_repeated_generation(self):
        self.prepare_portrait()
        record = database.session.query(WebsiteImageQuality).one()
        entry = self.progress.state["media_library"][0]
        self.assertEqual(record.assessment["preservation"]["regions"], self.regions["regions"])
        self.assertEqual(selected_image(record, self.content)[1], self.workspace.files()[entry["path"]])
        with Image.open(BytesIO(record.content)) as image:
            self.assertEqual(image.getpixel((300, 850)), (0, 0, 255))
            self.assertEqual(image.getpixel((0, 0)), (128, 128, 128))
        with patch("app.image_restoration.image_quality_call", side_effect=AssertionError("Repeated generation")):
            prepare_source_media(self.progress, self.fresh_workspace())
        receipt = copy.deepcopy(record.assessment)
        for change in [
            {"source_content_sha256": "0" * 64},
            {"policy": True},
            {"original_size": [167.0, 250]},
            {"regions": []},
            {"fidelity": {}},
            {"quality": {"kind": "PORTRAIT", "decision": "RESTORE"}},
        ]:
            record.assessment = {**receipt, "preservation": {**receipt["preservation"], **change}}
            with self.subTest(change=change), self.assertRaises(MediaUnavailable):
                selected_image(record, self.content)
        record.assessment = {**receipt, "preservation": None}
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Originalmarkierungen"):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertEqual(self.progress.state["stage"], "SOURCE_REVIEW")
        self.assertIsNone(self.progress.state["source_media_version"])

    def test_updated_output_hashes_cannot_hide_a_changed_preserved_original_marking(self):
        self.prepare_portrait()
        record = database.session.query(WebsiteImageQuality).one()
        with Image.open(BytesIO(record.content)) as image:
            candidate = image.convert("RGB")
        candidate.putpixel((300, 850), (255, 0, 0))
        content = marking_png(candidate)
        assessment = copy.deepcopy(record.assessment)
        assessment["preservation"]["output_pixels_sha256"] = hashlib.sha256(candidate.tobytes()).hexdigest()
        changed = SimpleNamespace(assessment=assessment, content=content, sha256=hashlib.sha256(content).hexdigest())
        with self.assertRaisesRegex(MediaUnavailable, "Originalpixeln"):
            validate_marking_preservation(changed, self.content)

    def test_unbounded_overlapping_ambiguous_or_distorted_marking_regions_never_allow_pixel_replacement(self):
        item = self.regions["regions"][0]
        invalid = [None, {"regions": {}}, {"regions": [item] * 5}, {"regions": [item, item]}]
        for field, value in [
            ("source", [0, 0, 1000, 1000]),
            ("candidate", [True, 0, 500, 500]),
            ("reason", ""),
            ("candidate", [210, 480, 390, 481]),
            ("source", [210, 480, 390, 900]),
        ]:
            invalid.append({"regions": [{**item, field: value}]})
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(MediaUnavailable):
                marking_regions(value, (167, 250), (1024, 1536))
