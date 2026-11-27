from app.rebuild_dependency_bindings import validate_embedded_record_references
from integration.support import IntegrationCase


class ParallelRebuildCases(IntegrationCase):
    def test_embedded_capability_cannot_claim_the_checked_hash_of_another_child(self):
        first, second = "a" * 64, "b" * 64
        context = {
            "verified_dependency_plans": [{"path": "pages/one.html", "record_sha256": first}, {"path": "pages/two.html", "record_sha256": second}],
            "capabilities": [{"id": "frame", "source": {"embedded_path": "pages/one.html"}}],
        }
        capability = {"id": "frame", "reason": "Benötigt geprüfte Einbettung", "acceptance": ["Erreichbar ist pages/one.html."]}
        for reference in ["pages/one.html", f"verified_plan_record_sha256 = `{first}`"]:
            validate_embedded_record_references({"capabilities": [{**capability, "implementation": reference}]}, context)
        with self.assertRaisesRegex(ValueError, "pages/one.html.*falsche Datensatzprüfsumme"):
            validate_embedded_record_references({"capabilities": [{**capability, "implementation": f"record_sha256 `{second}`"}]}, context)
