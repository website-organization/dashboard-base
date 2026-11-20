import hashlib
from unittest.mock import patch

from app.image_comparison import comparison_fields
from app.image_quality_cache import image_quality_policy
from app.media_process import MediaHttpUnavailable
from app.source_media_preparation import cached_source_images, prepare_source_media
from integration.image_quality import own_quality_image
from integration.media_cache_fixtures import MediaCacheCase


class ActualImageRecoveryCases(MediaCacheCase):
    def test_unselected_optional_candidate_is_not_promoted_into_required_media_or_quality_work(self):
        original, candidate = "https://own.example.invalid/1_product-fr.png", "https://own.example.invalid/3_product-fr.png"
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": original, "kind": "img"}]}]})

        def fetch(url):
            content = self.content if url == original else own_quality_image((256, 256))
            digest = hashlib.sha256(content).hexdigest()
            return {"extension": ".png", "content_type": "image/png", "source_sha256": digest, "sha256": digest, "final_url": url}, content

        with (
            patch("app.source_image_recovery.collect_public_media", side_effect=fetch),
            patch(
                "app.source_image_variant_evidence.assess_variant_comparison",
                return_value={**dict.fromkeys(comparison_fields, False), "findings": ["Unconfirmed optional original candidate"]},
            ),
            patch("app.image_quality_cache.image_quality_call") as quality,
        ):
            prepare_source_media(self.progress, self.workspace)
            quality.assert_not_called()
        self.assertEqual([entry["url"] for entry in self.progress.state["media_library"]], [original])
        self.assertNotIn(candidate, [entry["url"] for entry in self.progress.state["media_plan"]])

    def test_named_larger_candidates_are_secured_as_separate_optional_originals_and_reuse_their_exact_sql_bytes(self):
        original = "https://own.example.invalid/1_product-fr.png"
        candidate = "https://own.example.invalid/3_product-fr.png"
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": original, "kind": "img"}]}]})
        with patch("app.source_image_recovery.collect_public_media", side_effect=self.collect) as fetch:
            assets = cached_source_images(self.progress)
            self.assertEqual({call.args[0] for call in fetch.call_args_list}, {original, candidate})
            self.assertEqual([asset.source_url for asset in assets], [original, candidate])
            self.assertNotEqual(assets[0].path, assets[1].path)
            self.assertNotIn("source_image_variants", self.progress.state)
        with patch("app.source_image_recovery.collect_public_media") as fetch:
            self.assertEqual([asset.content for asset in cached_source_images(self.progress)], [self.content, self.content])
            fetch.assert_not_called()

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
        self.assertEqual(self.progress.state["source_media_library_policy"], 6)
        with patch("app.source_image_recovery.collect_public_media") as fetch:
            fresh = self.fresh_workspace()
            prepare_source_media(self.progress, fresh)
            fetch.assert_not_called()
        self.assertEqual(fresh.files()[entry["path"]], self.content)
        self.assertEqual(self.progress.state["source_image_recoveries"][original], entry["source_recovery"])
