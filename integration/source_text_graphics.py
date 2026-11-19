import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image, ImageDraw

from app.database import database
from app.models import WebsiteImageQuality
from app.rebuild_plan_materials import rebuild_materials
from app.source_image_information import source_information_policy
from app.source_media_preparation import prepare_source_media
from app.source_preservation import SourceFunctionUnavailable
from integration.fixtures import approved_customer
from integration.media_cache_fixtures import MediaCacheCase


class SourceTextGraphicCases(MediaCacheCase):
    def setUp(self):
        super().setUp()
        boundary = patch("app.source_image_recovery.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)
        image = Image.new("RGB", (186, 140), "white")
        ImageDraw.Draw(image).text((4, 4), "Kontakt 0123", fill="black")
        output = BytesIO()
        image.save(output, format="PNG")
        self.content = self.remote_content = output.getvalue()
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.answer = {"images": {self.digest: {"kind": "TEXT_GRAPHIC", "texts": ["Kontakt 0123"], "uncertain": False}}}
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": self.url, "kind": "panorama-content"}]}]}, media_plan=[])

    def prepare_text(self):
        with (
            patch("app.source_image_information.image_quality_call", return_value=self.answer) as reading,
            patch("app.image_quality_cache.image_quality_call", side_effect=AssertionError("Unnecessary bitmap classification")),
            patch("app.image_quality_cache.restore_source_image", side_effect=AssertionError("Unnecessary bitmap generation")),
        ):
            prepare_source_media(self.progress, self.workspace)
        self.assertEqual(reading.call_count, 2)

    def test_confirmed_text_graphic_supplies_exact_native_text_and_planning_evidence_without_bitmap_generation(self):
        self.prepare_text()
        entry = self.progress.state["media_library"][0]
        self.assertEqual(entry["quality"], "TEXT_GRAPHIC")
        self.assertEqual(entry["source_information"], {"source_sha256": self.digest, **self.answer["images"][self.digest]})
        self.assertEqual(self.workspace.files()[entry["path"]], self.content)
        with (
            patch("app.rebuild_plan_materials.rebuild_visual_metadata", return_value={}),
            patch("app.rebuild_plan_materials.rebuild_resource_texts", return_value=[]),
        ):
            prepared = rebuild_materials(self.progress, self.workspace, [], {})
        self.assertEqual(
            prepared["media"][0]["original_information_assessment"],
            {"policy": source_information_policy, "assessment": self.answer["images"][self.digest]},
        )
        self.assertIsNone(prepared["media"][0]["original_quality_assessment"])
        with patch("app.source_image_information.image_quality_call", side_effect=AssertionError("Repeated source reading")):
            prepare_source_media(self.progress, self.fresh_workspace())
        record = database.session.get(WebsiteImageQuality, (self.customer.id, self.digest, source_information_policy))
        record.assessment = {**record.assessment, "texts": ["Changed unrelated information"]}
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Bildtexte"):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertEqual(self.progress.state["stage"], "SOURCE_REVIEW")
        self.assertIsNone(self.progress.state["source_media_version"])

    def test_visual_information_still_requires_its_actual_bitmap_quality_assessment(self):
        self.answer["images"][self.digest]["kind"] = "VISUAL_CONTENT"
        quality = {"images": {self.digest: {"decision": "NATIVE_SIZE", "kind": "TECHNICAL"}}}
        with (
            patch("app.source_image_information.image_quality_call", return_value=self.answer),
            patch("app.image_quality_cache.image_quality_call", return_value=quality) as audit,
        ):
            prepare_source_media(self.progress, self.workspace)
        audit.assert_called_once()
        self.assertEqual(self.progress.state["media_library"][0]["quality"], "NATIVE_SIZE")

    def test_ready_text_graphic_cannot_reuse_foreign_customer_information_when_its_own_evidence_is_missing(self):
        self.prepare_text()
        record = database.session.get(WebsiteImageQuality, (self.customer.id, self.digest, source_information_policy))
        foreign = approved_customer(2)
        database.session.add(
            WebsiteImageQuality(customer_id=foreign.id, source_sha256=self.digest, policy=source_information_policy, assessment=record.assessment)
        )
        database.session.delete(record)
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Herkunftsnachweis"):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertEqual(self.progress.state["stage"], "SOURCE_REVIEW")
