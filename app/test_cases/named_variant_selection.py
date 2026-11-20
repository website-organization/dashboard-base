from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.image_comparison import comparison_fields
from app.source_function_inventory import inventory_digest
from app.source_image_named_variants import prepare_named_image_variants
from app.source_image_variant_evidence import prepared_variant_evidence, variant_identity, variant_program_sha256
from app.test_cases.named_image_variants import variant_asset


class NamedVariantSelectionCases(TestCase):
    def setUp(self):
        root = "https://own.example.invalid/"
        self.small = variant_asset(root + "1_probe-en.jpg", (100, 40))
        self.medium = variant_asset(root + "2_probe-en.jpg", (200, 80))
        self.large = variant_asset(root + "3_probe-en.jpg", (400, 160))
        self.assets = [self.small, self.medium, self.large]
        self.progress = SimpleNamespace(state={}, verify=lambda: None)
        self.progress.save = lambda stage, **values: self.progress.state.update(stage=stage, **values)

    def test_measured_originals_keep_their_own_pixels_while_every_cached_positive_and_negative_variant_receipt_remains_validated(self):
        records = [self.record(self.small, self.large), self.record(self.medium, self.large, "REJECTED")]
        stored = {inventory_digest(row["identity"]): row for row in records}
        self.progress.state = {"source_image_variants": {"policy": 2, "program_sha256": variant_program_sha256(), "records": stored}}
        originals = [self.small.source_url, self.medium.source_url]
        with patch("app.source_image_named_variants.assess_variant_record") as model:
            selected, aliases = prepare_named_image_variants(self.progress, self.assets, {}, originals, originals)
            self.assertEqual(selected, [self.small, self.medium])
            self.assertEqual(aliases, {})
            self.assertEqual(self.progress.state["source_image_variants"]["records"], stored)
            model.assert_not_called()

    def record(self, original, candidate, status="PASSED"):
        assessment = {**dict.fromkeys(comparison_fields, True), "findings": []}
        information = {asset.sha256: {"kind": "VISUAL_CONTENT", "texts": ["7 mm"], "uncertain": False} for asset in [original, candidate]}
        reason = None
        if status == "UNCERTAIN":
            information, reason, status = None, "Original information remains uncertain", "REJECTED"
        elif status == "REJECTED":
            information = None
            assessment.update(factual_content_preserved=False, findings=["Actual dimension differs"])
        content = {
            "identity": variant_identity(original, candidate),
            "assessment": assessment,
            "information": information,
            "reason": reason,
            "status": status,
        }
        return {**content, "sha256": inventory_digest(content)}

    def test_small_original_keeps_its_directly_proven_medium_when_larger_does_not_cover_every_alias(self):
        def assess(progress, original, candidate, identity):
            status = "UNCERTAIN" if original is self.small and candidate is self.large else "PASSED"
            record = self.record(original, candidate, status)
            self.assertEqual(record["identity"], identity)
            return record

        with patch("app.source_image_named_variants.assess_variant_record", side_effect=assess) as model:
            selected, aliases = prepare_named_image_variants(self.progress, self.assets, {})
            self.assertEqual(selected, [self.medium, self.large])
            self.assertEqual(aliases, {self.medium.source_url: [self.small.source_url]})
            self.assertEqual(model.call_count, 3)
            self.assertEqual(prepare_named_image_variants(self.progress, self.assets, {}), (selected, aliases))
            self.assertEqual(model.call_count, 3)
        evidence = prepared_variant_evidence(self.progress.state, {"url": self.medium.source_url, "source_urls": [self.small.source_url]})
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["identity"]["candidate_url"], self.medium.source_url)
        self.assertEqual(prepared_variant_evidence(self.progress.state, {"url": self.large.source_url, "source_urls": []}), [])

    def test_largest_variant_is_selected_only_with_complete_direct_proof_for_every_original(self):
        with patch("app.source_image_named_variants.assess_variant_record", side_effect=lambda p, a, b, i: self.record(a, b)) as model:
            selected, aliases = prepare_named_image_variants(self.progress, self.assets, {})
            self.assertEqual(selected, [self.large])
            self.assertEqual(aliases, {self.large.source_url: [self.small.source_url, self.medium.source_url]})
            self.assertEqual(model.call_count, 2)
            self.assertEqual(prepare_named_image_variants(self.progress, self.assets, {}), (selected, aliases))
            self.assertEqual(model.call_count, 2)
        evidence = prepared_variant_evidence(self.progress.state, {"url": self.large.source_url, "source_urls": aliases[self.large.source_url]})
        self.assertEqual({row["identity"]["original_url"] for row in evidence}, {self.small.source_url, self.medium.source_url})

    def test_negative_identical_byte_evidence_blocks_cached_shortcut_without_repeating_supported_comparisons(self):
        other = SimpleNamespace(**{**self.large.__dict__, "source_url": "https://own.example.invalid/old/probe-en.jpg"})
        records = [
            self.record(self.small, self.medium),
            self.record(self.medium, self.large),
            self.record(self.small, self.large),
            self.record(self.small, other, "REJECTED"),
        ]
        self.progress.state = {
            "source_image_variants": {
                "policy": 1,
                "program_sha256": variant_program_sha256(),
                "records": {inventory_digest(row["identity"]): row for row in records},
            }
        }
        with patch("app.source_image_named_variants.assess_variant_record") as model:
            selected, aliases = prepare_named_image_variants(self.progress, self.assets, {})
            self.assertEqual(selected, [self.medium, self.large])
            self.assertEqual(aliases, {self.medium.source_url: [self.small.source_url]})
            model.assert_not_called()
        self.assertEqual(self.progress.state["source_image_variants"]["policy"], 2)
