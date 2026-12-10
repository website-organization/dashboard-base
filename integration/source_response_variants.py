from types import SimpleNamespace
from unittest import TestCase

from app.source_response_variants import captured_response_variants


class SourceResponseVariantCases(TestCase):
    def row(self, digest, size=12):
        return SimpleNamespace(
            url="https://own.example.invalid/logstate.php",
            final_url="https://own.example.invalid/logstate.php",
            sha256=digest * 64,
            size=size,
            content_type="application/javascript",
        )

    def test_dynamic_response_variants_are_retained_with_deterministic_representative(self):
        first, second = self.row("a"), self.row("b")
        forward = captured_response_variants([first, second])
        self.assertEqual(forward, captured_response_variants([second, first]))
        entry = forward[first.url]
        self.assertTrue(entry["representative_only"])
        self.assertEqual(entry["sha256"], "a" * 64)
        self.assertEqual({variant["sha256"] for variant in entry["variants"]}, {"a" * 64, "b" * 64})

    def test_identical_response_is_deduplicated_and_conflicting_metadata_is_still_rejected(self):
        first = self.row("a")
        entry = captured_response_variants([first, first])[first.url]
        self.assertNotIn("variants", entry)
        self.assertNotIn("representative_only", entry)
        with self.assertRaisesRegex(ValueError, "Herkunftsmetadaten"):
            captured_response_variants([first, self.row("a", size=15)])
