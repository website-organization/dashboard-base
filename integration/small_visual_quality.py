import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.database import database
from app.image_quality_cache import image_quality_policy
from app.models import WebsiteImageQuality
from app.source_image_information import source_information_policy
from app.source_media_preparation import prepare_source_media
from app.source_preservation import SourceFunctionUnavailable
from integration.media_cache_fixtures import MediaCacheCase


class SmallVisualQualityCases(MediaCacheCase):
    def setUp(self):
        super().setUp()
        boundary = patch("app.source_image_recovery.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)
        image = Image.new("RGBA", (118, 47), (0, 0, 0, 0))
        image.putpixel((40, 20), (255, 255, 255, 255))
        output = BytesIO()
        image.save(output, format="PNG")
        self.content = self.remote_content = output.getvalue()
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.information = {"images": {self.digest: {"kind": "VISUAL_CONTENT", "texts": ["ORIGINAL.EXAMPLE"], "uncertain": False}}}
        self.quality = {"images": {self.digest: {"decision": "NATIVE_SIZE", "kind": "ICON"}}}
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": self.url, "kind": "panorama-content"}]}]}, media_plan=[])

    def prepare(self):
        with (
            patch("app.source_image_information.image_quality_call", return_value=self.information),
            patch("app.image_quality_cache.image_quality_call", return_value=self.quality) as audit,
        ):
            prepare_source_media(self.progress, self.workspace)
        return audit

    def test_small_visual_information_requires_real_quality_audit_with_visible_transparency_and_current_ready_cache(self):
        audit = self.prepare()
        audit.assert_called_once()
        with Image.open(BytesIO(audit.call_args.args[0][0])) as reference:
            self.assertEqual(reference.size, (236, 47))
            self.assertEqual(reference.getpixel((0, 0)), (255, 255, 255))
            self.assertEqual(reference.getpixel((118, 0)), (0, 0, 0))
            self.assertEqual(reference.getpixel((158, 20)), (255, 255, 255))
        entry = self.progress.state["media_library"][0]
        self.assertEqual((entry["quality"], entry["width"], entry["height"]), ("NATIVE_SIZE", 118, 47))
        with patch("app.image_quality_cache.image_quality_call", side_effect=AssertionError("Unexpected repeated quality call")):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertEqual(self.workspace.files()[entry["path"]], self.content)

    def test_ready_visual_information_without_own_quality_or_with_changed_source_facts_cannot_skip_the_audit(self):
        self.prepare()
        record = database.session.get(WebsiteImageQuality, (self.customer.id, self.digest, image_quality_policy))
        database.session.delete(record)
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Bildnachweis"):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertIsNone(self.progress.state["source_media_version"])
        self.prepare()
        information = database.session.get(WebsiteImageQuality, (self.customer.id, self.digest, source_information_policy))
        information.assessment = {**information.assessment, "texts": ["OTHER.EXAMPLE"]}
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Bildtexte"):
            prepare_source_media(self.progress, self.fresh_workspace())

    def test_blurry_small_icon_stays_blocked_instead_of_using_its_native_dimensions_as_quality_evidence(self):
        self.quality["images"][self.digest]["decision"] = "AUTHENTIC_REQUIRED"
        with self.assertRaisesRegex(SourceFunctionUnavailable, "nicht ausreichend scharf"):
            self.prepare()
        self.assertEqual(self.progress.state["source_image_failure"]["original_size"], [118, 47])
        self.assertNotIn("source_media_version", self.progress.state)

    def test_malformed_cached_native_quality_remains_visible_and_cannot_unlock_ready_media(self):
        self.prepare()
        record = database.session.get(WebsiteImageQuality, (self.customer.id, self.digest, image_quality_policy))
        record.assessment = {"decision": "NATIVE_SIZE", "kind": "INVENTED"}
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Bildentscheidung"):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertEqual(self.progress.state["stage"], "SOURCE_REVIEW")
