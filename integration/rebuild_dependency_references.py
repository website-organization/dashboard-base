from unittest import TestCase

from app.rebuild_dependency_bindings import validate_embedded_record_references


class RebuildDependencyReferenceCases(TestCase):
    def test_frame_group_cannot_claim_input_or_coverage_hash_as_verified_record_hash(self):
        context = {"verified_dependency_plans": [{"path": "pages/tour.html", "record_sha256": "a" * 64}], "capabilities": []}
        group = {
            "kind": "FRAME",
            "reason": "Own verified tour",
            "acceptance": ["Tour works"],
            "implementation": "pages/tour.html verified_plan_record_sha256=" + "b" * 64,
        }
        plan = {"groups": [group], "capabilities": [], "overrides": []}
        with self.assertRaisesRegex(ValueError, "Datensatzprüfsumme"):
            validate_embedded_record_references(plan, context)
        group["implementation"] = "pages/tour.html verified_plan_record_sha256=" + "a" * 64
        validate_embedded_record_references(plan, context)
        group["implementation"] = "Use the verified pages/tour.html"
        validate_embedded_record_references(plan, context)
