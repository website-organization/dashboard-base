from copy import deepcopy
from unittest import TestCase

from app.website_mapping_findings import mapping_finding_schema, normalize_mapping_findings
from app.website_planning_finding_records import planning_finding_record
from app.website_planning_findings import blocks_planning_phase
from app.website_planning_validation import validate_schema


class MappingImplementationFindingCases(TestCase):
    def finding(self, owner="IMPLEMENTATION", source=None):
        return {
            "owner": owner,
            "page_id": "details",
            "subject": "Folgeanpassung der neuen Lösung",
            "reason": "Die neue Lösung benötigt dazu passende Inhalte.",
            "next_action": "Inhalte und Verweise anhand der gewählten neuen Lösung zusammenhängend anpassen.",
            "status": "OPEN",
            "kind": "MISSING_EVIDENCE",
            "source_finding_id": source,
            "element_ids": ["original-text"],
            "evidence": "Originalinhalt und neue Designentscheidung sind vorhanden.",
            "missing_evidence": "Die neue Umsetzung existiert noch nicht in den Originaldaten.",
        }

    def normalize(self, finding, design=None):
        return normalize_mapping_findings(
            {"elements": [{"id": "original-text"}], "findings": [finding]},
            [{"id": "original-text", "kind": "TEXT"}],
            design or {},
        )["findings"][0]

    def test_target_tasks_are_documented_with_their_full_handoff(self):
        for subject in ("Anbieterhinweise anpassen", "Einwilligung anpassen", "Links nach Seitenwechsel anpassen"):
            with self.subTest(subject=subject):
                original = self.finding()
                original["subject"] = subject
                normalized = self.normalize(deepcopy(original))
                self.assertEqual(normalized["status"], "DOCUMENTED")
                self.assertEqual(normalized["kind"], "IMPLEMENTATION_NOTE")
                self.assertIsNone(normalized["missing_evidence"])
                for field in ("owner", "next_action", "reason", "evidence", "element_ids"):
                    self.assertEqual(normalized[field], original[field])
                validate_schema(normalized, mapping_finding_schema(["original-text"], ["details"], []))
                record = planning_finding_record(normalized, 1, "MAPPING")
                self.assertFalse(blocks_planning_phase({"code": "planning-contradiction", **record}, 6))

    def test_open_design_origin_does_not_force_an_executable_task_to_remain_open(self):
        previous = {"id": "design-origin", **self.finding("MAPPING")}
        design = {"findings": [previous]}
        normalized = self.normalize(self.finding(source="design-origin"), design)
        self.assertEqual(normalized["source_finding_id"], "design-origin")
        self.assertEqual((normalized["owner"], normalized["status"]), ("IMPLEMENTATION", "DOCUMENTED"))
        self.assertEqual(previous["status"], "OPEN")

    def test_actual_missing_original_information_and_conflicts_remain_open(self):
        for kind in ("MISSING_EVIDENCE", "CONFLICTING_REQUIREMENTS"):
            with self.subTest(kind=kind):
                finding = self.finding("MAPPING")
                finding.update(kind=kind, missing_evidence="Unbekannte erforderliche Anbieterangabe" if kind == "MISSING_EVIDENCE" else None)
                self.assertEqual(self.normalize(deepcopy(finding)), finding)
