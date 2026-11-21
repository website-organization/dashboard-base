from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.rebuild_plan_assessment import assess_rebuild_proposal
from app.rebuild_plan_delta import apply_rebuild_delta, rebuild_delta_schema
from app.rebuild_plan_refinement import can_refine_rebuild_record
from app.rebuild_plan_storage import rebuild_record
from integration.rebuild_plan_fixture import rebuild_proposal, rebuild_review


class RebuildPlanDeltaCases(TestCase):
    def setUp(self):
        self.context = {
            "page_index": 0,
            "source_sha256": "a" * 64,
            "missing_source_information": [],
            "groups": [
                {"kind": "TEXT", "items": [{"id": "text", "kind": "TEXT", "source": "Original"}]},
                {"kind": "MEDIA", "items": [{"id": "image", "kind": "MEDIA", "source": {"url": "https://source.invalid/image"}}]},
                {"kind": "FINDING", "items": [{"id": "finding", "kind": "FINDING", "source": "Ungeklärter Originalbefund"}]},
            ],
            "capabilities": [{"id": "link", "kind": "LINK", "source": {"url": "https://source.invalid/"}}],
        }
        plan = rebuild_proposal(self.context)
        decision = {key: value for key, value in plan["groups"][1].items() if key != "kind"}
        plan["overrides"] = [{"id": "image", **decision}]
        self.previous = rebuild_record(plan, self.context, rebuild_review())
        self.assertEqual(self.previous["status"], "BLOCKED")
        self.delta = {
            "overview": None,
            "layout": None,
            "improvements": None,
            "blockers": None,
            "groups": [],
            "overrides": [],
            "capabilities": [],
            "findings": [],
            "remove_overrides": [],
        }

    def test_targeted_changes_preserve_every_other_value_source_position_and_original_record(self):
        before = deepcopy(self.previous)
        change = deepcopy(self.previous["plan"]["overrides"][0])
        change["implementation"] = "Bestätigten Originalwortlaut unverändert darstellen."
        delta = {**self.delta, "overrides": [change]}
        result = apply_rebuild_delta(self.context, self.previous, delta)
        expected = deepcopy(self.previous["plan"])
        expected["overrides"] = [change]
        self.assertEqual(result, expected)
        self.assertEqual(self.previous, before)
        record = rebuild_record(result, self.context)
        self.assertEqual(record["status"], "PROPOSED")
        self.assertIsNone(record["review"])
        self.assertTrue(record["blockers"])

    def test_foreign_duplicate_conflicting_and_malformed_changes_are_rejected(self):
        own = deepcopy(self.previous["plan"]["overrides"][0])
        invalid = [
            {**self.delta, "status": "READY"},
            {**self.delta, "groups": [{"kind": "foreign"}]},
            {**self.delta, "groups": {}},
            {**self.delta, "overrides": [{**own, "id": "foreign"}]},
            {**self.delta, "overrides": [own, own]},
            {**self.delta, "overrides": [own], "remove_overrides": ["image"]},
            {**self.delta, "remove_overrides": ["foreign"]},
            {**self.delta, "remove_overrides": ["image", "image"]},
            {**self.delta, "capabilities": [{"id": "foreign"}]},
            {**self.delta, "findings": [{"id": "foreign"}]},
        ]
        for delta in invalid:
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                apply_rebuild_delta(self.context, self.previous, delta)

    def test_foreign_tampered_or_already_revised_sources_fail_before_any_model_call(self):
        invalid = [
            {**self.previous, "status": "READY"},
            {**self.previous, "input_sha256": "f" * 64},
            {**self.previous, "previous_attempts": [self.previous]},
        ]
        changed = deepcopy(self.previous)
        changed["plan"]["overview"] = "Unbemerkt geänderter alter Vorschlag"
        invalid.append(changed)
        for previous in invalid:
            with self.subTest(previous=previous), patch("app.rebuild_plan_assessment.assess_source_functions") as model:
                with self.assertRaises(ValueError):
                    assess_rebuild_proposal(self.context, previous_attempt=previous)
                model.assert_not_called()

    def test_only_explicit_optional_overrides_can_be_removed_without_deleting_required_decisions(self):
        self.assertEqual(apply_rebuild_delta(self.context, self.previous, self.delta), self.previous["plan"])
        result = apply_rebuild_delta(self.context, self.previous, {**self.delta, "remove_overrides": ["image"]})
        self.assertEqual(result["overrides"], [])
        for key in ["groups", "capabilities", "findings", "blockers"]:
            self.assertEqual(result[key], self.previous["plan"][key])
        self.assertTrue(rebuild_record(result, self.context)["blockers"])

    def test_new_bound_word_allows_one_more_repair_and_remains_required_even_if_the_next_review_misses_it(self):
        image = {"url": "https://source.invalid/image", "path": "assets/own.jpg", "sha256": "a" * 64}
        binding = {"image_alternatives": [{"path": image["path"], "file_sha256": image["sha256"]}]}
        context = {**self.context, "prepared_materials": {"media": [image], "interactions": [binding]}}
        plan = self.previous["plan"]
        first = rebuild_record(plan, context, rebuild_review())
        finding = {
            "subject": "Unabhängiger Originalwortlaut: assets/own.jpg",
            "reason": "Vollständig lesbarer Originaltext fehlt in der eigenen Medienentscheidung: VN",
            "next_action": "Aufschrift im Gerätebild prüfen",
        }
        negative = {**rebuild_review(), "findings": [finding]}
        second = rebuild_record(plan, context, negative, [first])
        self.assertTrue(can_refine_rebuild_record(second, context))
        self.assertEqual(apply_rebuild_delta(context, second, self.delta), plan)
        missing = rebuild_record(plan, context, rebuild_review(), [second])
        self.assertTrue(any(item["reason"] == finding["reason"] for item in missing["blockers"]))
        self.assertFalse(can_refine_rebuild_record(missing, context))
        edit = deepcopy(plan["overrides"][0])
        edit["implementation"] += " Beide Monitore tragen die Aufschrift VN."
        updated = apply_rebuild_delta(context, second, {**self.delta, "overrides": [edit]})
        final = rebuild_record(updated, context, rebuild_review(), [second])
        self.assertFalse(any(item["reason"] == finding["reason"] for item in final["blockers"]))
        self.assertEqual(final["previous_attempts"], [second])
        repeated = rebuild_record(plan, context, negative, [rebuild_record(plan, context, negative)])
        self.assertFalse(can_refine_rebuild_record(repeated, context))

    def test_distinct_failure_after_verified_progress_permits_a_second_independent_repair(self):
        plan = self.previous["plan"]
        first = rebuild_record(plan, self.context, {**rebuild_review(), "information_preserved": False})
        improved = {**plan, "overview": "Die geklärten Bildbeschriftungen sind im Nachbauplan verankert."}
        finding = {"subject": "Alias", "reason": "Relative Medienadresse hat eine falsche Basis.", "next_action": "Kanonischen Einstieg festlegen."}
        review = {**rebuild_review(), "functions_feasible": False, "findings": [finding]}
        second = rebuild_record(improved, self.context, review, [first])
        self.assertTrue(can_refine_rebuild_record(second, self.context))
        self.assertEqual(apply_rebuild_delta(self.context, second, self.delta), improved)
        self.assertFalse(can_refine_rebuild_record(rebuild_record(improved, self.context, review, [second]), self.context))
        for proposal, response in [(plan, review), (improved, {**review, "information_preserved": False}), (improved, {**review, "findings": []})]:
            self.assertFalse(can_refine_rebuild_record(rebuild_record(proposal, self.context, response, [first]), self.context))

    def test_actual_assessment_uses_delta_contract_and_bounded_feedback_but_returns_a_complete_plan(self):
        changed = {**self.delta, "overview": "Gezielt berichtigter vollständiger Nachbauplan."}
        invalid = {**changed, "approval": True}
        with patch("app.rebuild_plan_assessment.assess_source_functions", side_effect=[invalid, changed]) as model:
            result = assess_rebuild_proposal(self.context, previous_attempt=self.previous)
        self.assertEqual(model.call_count, 2)
        prompt, schema, _images = model.call_args.args
        self.assertEqual(prompt["validation_feedback"]["previous_response"], invalid)
        self.assertIn("remove_overrides", schema["properties"])
        self.assertNotIn("page_index", schema["properties"])
        self.assertEqual(schema, rebuild_delta_schema(self.context, self.previous))
        expected = {**self.previous["plan"], "overview": changed["overview"]}
        self.assertEqual(result, expected)
