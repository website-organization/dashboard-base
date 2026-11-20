import hashlib
from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from app.image_comparison import comparison_fields
from app.media_process import MediaUnavailable
from app.source_image_named_variants import named_variants_ready, prepare_named_image_variants
from app.source_image_variant_candidates import larger_image_candidate, named_image_dimensions, named_image_groups


def variant_asset(url, size, color="white"):
    output = BytesIO()
    Image.new("RGB", size, color).save(output, format="JPEG")
    content = output.getvalue()
    return SimpleNamespace(source_url=url, content_type="image/jpeg", content=content, sha256=hashlib.sha256(content).hexdigest())


class NamedImageVariantCases(TestCase):
    def setUp(self):
        self.small = variant_asset("https://own.example.invalid/1_probe-en.jpg", (270, 100))
        self.large = variant_asset("https://own.example.invalid/cms/probe-en.jpg", (540, 200))
        self.assets = [self.small, self.large]
        self.progress = SimpleNamespace(state={}, verify=lambda: None)
        self.progress.save = lambda stage, **values: self.progress.state.update(stage=stage, **values)
        self.assessment = {**dict.fromkeys(comparison_fields, True), "findings": []}

    def information(self, changed=False):
        return {
            "images": {
                asset.sha256: {"kind": "VISUAL_CONTENT", "texts": ["8 mm" if changed and asset is self.large else "7 mm"], "uncertain": False}
                for asset in self.assets
            }
        }

    def test_named_candidates_preserve_origin_language_aspect_and_animated_frames(self):
        unrelated = [
            variant_asset("https://foreign.example.invalid/probe-en.jpg", (540, 200)),
            variant_asset("https://own.example.invalid/probe-fr.jpg", (540, 200)),
            variant_asset("https://own.example.invalid/probe-en.jpg?version=2", (540, 200)),
        ]
        self.assertEqual(named_image_groups([*self.assets, *unrelated]), [self.assets])
        dimensions = named_image_dimensions(self.assets)
        self.assertTrue(larger_image_candidate(self.small, self.large, dimensions))
        dimensions[self.large.source_url] = (540, 300)
        self.assertFalse(larger_image_candidate(self.small, self.large, dimensions))
        animated = variant_asset("https://own.example.invalid/probe-en.png", (540, 200))
        output = BytesIO()
        Image.new("RGB", (540, 200), "red").save(
            output, format="PNG", save_all=True, append_images=[Image.new("RGB", (540, 200), "blue")], duration=50, loop=0
        )
        animated.content, animated.content_type = output.getvalue(), "image/png"
        animated.sha256 = hashlib.sha256(animated.content).hexdigest()
        self.assertNotIn(animated.source_url, named_image_dimensions([self.small, animated]))

    def test_verified_named_variant_reuses_only_exact_evidence_and_preserves_every_alias(self):
        with (
            patch("app.source_image_variant_evidence.assess_variant_comparison", return_value=self.assessment) as compare,
            patch("app.source_image_variant_evidence.image_quality_call", return_value=self.information()) as read,
        ):
            selected, aliases = prepare_named_image_variants(
                self.progress, self.assets, {self.small.source_url: ["https://own.example.invalid/tiny"]}
            )
            self.assertEqual(selected, [self.large])
            self.assertEqual(aliases[self.large.source_url], [self.small.source_url, "https://own.example.invalid/tiny"])
            self.assertEqual(read.call_count, 2)
            self.assertEqual([Image.open(BytesIO(call.args[0][0])).size for call in read.call_args_list], [(1620, 600), (1890, 700)])
            repeated = prepare_named_image_variants(self.progress, self.assets, {})
            self.assertEqual(repeated, ([self.large], {self.large.source_url: [self.small.source_url]}))
            compare.assert_called_once()
        self.progress.state["source_image_variant_policy"] = 1
        self.assertTrue(named_variants_ready(self.progress.state))
        record = next(iter(self.progress.state["source_image_variants"]["records"].values()))
        record["assessment"]["factual_content_preserved"] = False
        with self.assertRaises(MediaUnavailable):
            named_variants_ready(self.progress.state)

    def test_named_variants_reject_factual_changes_and_unreadable_information_despite_larger_dimensions(self):
        for changed, uncertain in [(True, False), (False, True)]:
            information = self.information(changed)
            if uncertain:
                information["images"][self.small.sha256]["uncertain"] = True
            self.progress.state = {}
            with (
                patch("app.source_image_variant_evidence.assess_variant_comparison", return_value=self.assessment),
                patch("app.source_image_variant_evidence.image_quality_call", return_value=information),
            ):
                self.assertEqual(prepare_named_image_variants(self.progress, self.assets, {}), (self.assets, {}))
            record = next(iter(self.progress.state["source_image_variants"]["records"].values()))
            self.assertEqual(record["status"], "REJECTED")
            self.assertTrue(record["reason"])

    def test_negative_comparison_and_changed_original_bytes_never_unlock_alias_selection(self):
        negative = {**self.assessment, "factual_content_preserved": False, "findings": ["Actual dimension differs"]}
        with (
            patch("app.source_image_variant_evidence.assess_variant_comparison", return_value=negative),
            patch("app.source_image_variant_evidence.image_quality_call") as read,
        ):
            self.assertEqual(prepare_named_image_variants(self.progress, self.assets, {}), (self.assets, {}))
            read.assert_not_called()
            self.large.content = variant_asset(self.large.source_url, (540, 200), "blue").content
            with self.assertRaises(MediaUnavailable):
                prepare_named_image_variants(self.progress, self.assets, {})
