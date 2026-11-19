from unittest.mock import patch

from app.image_quality_cache import image_quality_policy
from app.media_process import MediaHttpUnavailable
from app.source_media_preparation import prepare_source_media
from integration.media_cache_fixtures import MediaCacheCase


class ActualImageRecoveryCases(MediaCacheCase):
    def test_declared_image_recovery_upgrades_old_preparation_and_retains_original_provenance_across_restart(self):
        original = "https://own.example.invalid/nextshopcms/4_"
        candidate = "https://own.example.invalid/nextshopcms/cmsimage.asp?id=3190&fkt=4"
        source = {
            "pages": [
                {
                    "media": [{"url": original, "kind": "img"}],
                    "interactive_elements": [
                        {"tag": "img", "attributes": {"src": "4_", "data-nxs-id": "3190", "data-nxs-s": "4"}, "parent": None, "text": ""}
                    ],
                }
            ]
        }
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source=source, media_plan=[], source_media_version=image_quality_policy, source_media_library_policy=1)
        with patch("app.source_image_recovery.collect_public_media", side_effect=[MediaHttpUnavailable(404), self.collect(candidate)]) as fetch:
            prepare_source_media(self.progress, self.workspace)
        self.assertEqual(fetch.call_count, 2)
        entry = self.progress.state["media_library"][0]
        self.assertEqual(entry["url"], original)
        self.assertEqual(entry["source_recovery"]["url"], candidate)
        self.assertEqual(entry["source_recovery"]["original_status"], 404)
        self.assertEqual(self.workspace.files()[entry["path"]], self.content)
        self.assertEqual(self.progress.state["source_media_library_policy"], 2)
        with patch("app.source_image_recovery.collect_public_media") as fetch:
            fresh = self.fresh_workspace()
            prepare_source_media(self.progress, fresh)
            fetch.assert_not_called()
        self.assertEqual(fresh.files()[entry["path"]], self.content)
        self.assertEqual(self.progress.state["source_image_recoveries"][original], entry["source_recovery"])
