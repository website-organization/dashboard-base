import hashlib
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.rebuild_image_reading import normalized_original_words, original_word_findings, read_original_image_words, validate_image_readings
from app.rebuild_plan_assessment import assess_rebuild_proposal, assess_rebuild_review
from app.rebuild_scope_policy import bound_scope_instructions, rebuild_scope_instructions
from app.source_function_inventory import inventory_digest


class RebuildScopePolicyCases(TestCase):
    def test_source_ambiguity_requires_original_pixel_proof_and_never_excuses_missing_confirmed_wording(self):
        context, _, reading = self.image_case()
        context.update(source_sha256="c" * 64, original_catalogue_sha256="d" * 64)
        asset = context["prepared_materials"]["media"][0]
        asset.update(quality="ORIGINAL_SIZE", width=4, height=3)
        asset["original_display"] = {
            "policy": 1,
            "source_sha256": "c" * 64,
            "catalogue_sha256": "d" * 64,
            "source_content_sha256": asset["sha256"],
            "content_sha256": asset["sha256"],
            "pixels": [4, 3],
        }
        reading["readings"][0]["uncertain"] = True
        plan = {"groups": [{"kind": "MEDIA", "implementation": "Literal Company"}], "overrides": []}
        for change in [{}, {"source_sha256": "e" * 64}, {"catalogue_sha256": "e" * 64}, {"content_sha256": "e" * 64}, {"pixels": [8, 6]}]:
            changed = deepcopy(context)
            changed["prepared_materials"]["media"][0]["original_display"].update(change)
            with self.subTest(change=change):
                self.assertEqual(bool(original_word_findings(changed, plan, reading["readings"])), bool(change))
        plan["groups"][0]["implementation"] = "Literal-Company"
        self.assertTrue(original_word_findings(context, plan, reading["readings"]))
        self.assertEqual(normalized_original_words("Capteurs d’humidité"), normalized_original_words("Capteurs d'humidité"))
        self.assertNotEqual(normalized_original_words("5′"), normalized_original_words("5'"))
        self.assertEqual(normalized_original_words("MKA 120"), normalized_original_words("MKA120"))
        self.assertNotEqual(normalized_original_words("MKA120"), normalized_original_words("MKA121"))

    def image_case(self):
        image = b"own bound original image"
        asset = {"path": "assets/own.png", "sha256": "a" * 64, "url": "https://source.invalid/own.png"}
        context = {
            "page_index": 0,
            "capabilities": [],
            "groups": [{"kind": "MEDIA", "items": [{"id": "own", "kind": "MEDIA", "source": {"url": asset["url"]}}]}],
            "prepared_materials": {
                "media": [asset],
                "interactions": [{"image_alternatives": [{"path": asset["path"], "file_sha256": asset["sha256"]}]}],
            },
            "visual_evidence": [{"bytes": len(image), "sha256": hashlib.sha256(image).hexdigest()}],
        }
        context["scope_policy_sha256"] = inventory_digest(rebuild_scope_instructions(context))
        reading = {"readings": [{"path": asset["path"], "texts": ["Literal Company"], "uncertain": False}]}
        return context, image, reading

    def test_blind_reading_has_no_proposal_and_blocks_an_inserted_hyphen_despite_a_positive_model_review(self):
        context, image, reading = self.image_case()
        approved = {key: True for key in ["coverage_complete", "information_preserved", "functions_feasible"]}
        approved.update(media_sharpness_evidenced=True, improvement_explained=True, uncertain=False, findings=[])
        for wording, blocked in [("Literal-Company", True), ("Literal Company", False), ("LITERAL  COMPANY", False)]:
            plan = {"groups": [{"kind": "MEDIA", "implementation": wording}], "overrides": [], "findings": []}
            with (
                self.subTest(wording=wording),
                patch("app.rebuild_image_reading.assess_source_functions", return_value=reading) as blind,
                patch("app.rebuild_plan_assessment.assess_source_functions", return_value=approved),
            ):
                result = assess_rebuild_review(context, plan, [image])
                self.assertEqual(result["uncertain"], blocked)
                self.assertEqual(result["information_preserved"], not blocked)
                self.assertEqual(bool(result["findings"]), blocked)
                prompt = blind.call_args.args[0]
                self.assertTrue(prompt["required_image_inspection"])
                self.assertNotIn(wording, str(prompt))
                self.assertNotIn("Literal Company", str(prompt))
                self.assertNotIn("proposed_plan", prompt)
                self.assertNotIn("previous_attempt", prompt)
        with (
            patch("app.rebuild_image_reading.assess_source_functions") as blind,
            patch("app.rebuild_plan_assessment.assess_source_functions", return_value=approved),
        ):
            self.assertEqual(assess_rebuild_review({"page_index": 0, "groups": [], "capabilities": []}, {"findings": []}), approved)
            blind.assert_not_called()

    def test_blind_reading_rejects_foreign_duplicate_missing_and_invalid_source_facts_with_bounded_feedback(self):
        context, image, valid = self.image_case()
        targets = {entry["path"]: entry for entry in context["prepared_materials"]["media"]}
        invalid = [{"readings": []}, {"readings": [*valid["readings"], *valid["readings"]]}]
        for key, value in [("path", "foreign.png"), ("path", []), ("uncertain", 1), ("texts", ["unbound\nline"])]:
            changed = deepcopy(valid)
            changed["readings"][0][key] = value
            invalid.append(changed)
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_image_readings(value, targets)
        with patch("app.rebuild_image_reading.assess_source_functions", side_effect=[invalid[0], valid]) as blind:
            self.assertEqual(read_original_image_words(context, [image]), valid["readings"])
            self.assertEqual(blind.call_count, 2)
            self.assertIn("validation_feedback", blind.call_args.args[0])
        with patch("app.rebuild_image_reading.assess_source_functions", return_value=invalid[0]) as blind:
            with self.assertRaises(ValueError):
                read_original_image_words(context, [image])
            self.assertEqual(blind.call_count, 2)
        changed = deepcopy(context)
        changed["prepared_materials"]["media"][0]["sha256"] = "b" * 64
        with patch("app.rebuild_image_reading.assess_source_functions") as blind:
            with self.assertRaises(ValueError):
                read_original_image_words(changed, [image])
            blind.assert_not_called()

    def test_scoped_rules_reach_both_models_and_changed_or_removed_rule_identity_prevents_model_execution(self):
        image_materials = self.image_case()[0]["prepared_materials"]
        for materials, expected in [
            ({"map_replacements": [{"original_runtime": "UNVERIFIED_CONFIGURATION_ONLY"}]}, "fachliche Ersetzungsentscheidung"),
            (image_materials, "ergänze angeschnittene Wörter nicht"),
            (image_materials, "Inhaltssprache der Originalseite"),
        ]:
            with self.subTest(materials=materials):
                self.assert_scope_binding(materials, expected)

    def assert_scope_binding(self, materials, expected):
        context = {"page_index": 0, "groups": [], "capabilities": [], "prepared_materials": materials}
        instructions = rebuild_scope_instructions(context)
        context["scope_policy_sha256"] = inventory_digest(instructions)
        self.assertIn(expected, instructions)
        self.assertEqual(bound_scope_instructions(context), instructions)
        readings = self.image_case()[2]["readings"] if materials.get("interactions") else []
        options = {"original_readings": readings}
        for invoke, arguments in [(assess_rebuild_proposal, {}), (assess_rebuild_review, {"plan": {"findings": []}})]:
            with patch("app.rebuild_plan_assessment.assess_source_functions", side_effect=RuntimeError("own model boundary")) as model:
                with self.assertRaisesRegex(RuntimeError, "own model boundary"):
                    invoke(context, **options, **arguments)
                self.assertIn(instructions, model.call_args.args[0]["instructions"])
                for digest in [None, "a" * 64]:
                    changed = deepcopy(context)
                    if digest is None:
                        del changed["scope_policy_sha256"]
                    else:
                        changed["scope_policy_sha256"] = digest
                    model.reset_mock()
                    with self.assertRaisesRegex(ValueError, "Bereichsspezifische Planungsregeln"):
                        invoke(changed, **options, **arguments)
                    model.assert_not_called()
        self.assertEqual(bound_scope_instructions({}), "")
        changed = deepcopy(context)
        changed["visual_evidence"] = [{"archive_execution": {"errors": ["ORIGINAL_SCRIPT_ERROR: own failure"]}}]
        with self.assertRaisesRegex(ValueError, "Bereichsspezifische Planungsregeln"):
            bound_scope_instructions(changed)
