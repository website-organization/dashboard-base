import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.agent_context import AgentRequestError
from app.database import database
from app.media_process import MediaUnavailable
from app.models import Target, WebsiteImageQuality
from app.source_media_preparation import prepare_source_media
from integration.media_cache_fixtures import MediaCacheCase


def own_quality_image(size):
    output = BytesIO()
    Image.new("RGB", size, (15, 60, 120)).save(output, format="PNG")
    return output.getvalue()


class ActualImagePreparationCases(MediaCacheCase):
    def prepare(self):
        boundary = patch("app.source_media_preparation.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)
        self.content = self.remote_content = own_quality_image((64, 128))
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": self.url, "kind": "img"}]}]}, media_plan=[])

    def test_source_image_preparation_and_restart_reuse_exact_independent_cached_restoration(self):
        self.prepare()
        sharp = own_quality_image((1024, 2048))
        assessment = {"images": {self.digest: {"decision": "RESTORE", "kind": "PHOTO"}}}
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=assessment) as audit,
            patch("app.image_quality_cache.restore_source_image", return_value=sharp) as restore,
        ):
            prepare_source_media(self.progress, self.workspace)
            audit.assert_called_once()
            restore.assert_called_once_with(self.content, (64, 128))
        entry = self.progress.state["media_library"][0]
        self.assertEqual((entry["quality"], entry["width"], entry["height"]), ("RESTORE", 1024, 2048))
        self.assertEqual(self.workspace.files()[entry["path"]], sharp)
        self.assertEqual(self.progress.state["stage"], "SOURCE_MEDIA_READY")
        self.transport.assert_called_once_with(self.url)
        fresh = self.fresh_workspace()
        with patch("app.image_quality_cache.image_quality_call") as audit:
            prepare_source_media(self.progress, fresh)
            audit.assert_not_called()
        self.assertEqual(fresh.files()[entry["path"]], sharp)
        self.progress.state.pop("source_media_version")
        with patch("app.image_quality_cache.image_quality_call") as audit, patch("app.image_quality_cache.restore_source_image") as restore:
            prepare_source_media(self.progress, self.fresh_workspace())
            audit.assert_not_called()
            restore.assert_not_called()
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 1)

    def test_original_sizes_and_corrupt_restoration_cache_never_silently_become_generated_success(self):
        self.prepare()
        assessment = {"images": {self.digest: {"decision": "NATIVE_SIZE", "kind": "TECHNICAL"}}}
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=assessment),
            patch("app.image_quality_cache.restore_source_image") as restore,
        ):
            prepare_source_media(self.progress, self.workspace)
            restore.assert_not_called()
        entry = self.progress.state["media_library"][0]
        self.assertEqual((entry["width"], entry["height"], entry["quality"]), (64, 128, "NATIVE_SIZE"))
        record = database.session.query(WebsiteImageQuality).one()
        record.assessment = {"decision": "RESTORE", "kind": "PHOTO"}
        record.content, record.sha256 = b"Own corrupt generated image", "a" * 64
        database.session.commit()
        self.progress.state.pop("source_media_version")
        with self.assertRaises(MediaUnavailable):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertNotEqual(self.progress.state["stage"], "SOURCE_MEDIA_READY")

    def test_consent_revocation_during_image_audit_prevents_accepting_or_publishing_its_result(self):
        self.prepare()

        def revoked(*arguments):
            database.session.get(Target, self.customer.target_id).email_approved = False
            database.session.commit()
            return {"images": {self.digest: {"decision": "KEEP", "kind": "PHOTO"}}}

        with patch("app.image_quality_cache.image_quality_call", side_effect=revoked), self.assertRaises(AgentRequestError):
            prepare_source_media(self.progress, self.workspace)
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
        self.assertNotIn("source_media_version", self.progress.state)
        self.assertEqual(self.workspace.files(), {"index.html": b"Own index"})
