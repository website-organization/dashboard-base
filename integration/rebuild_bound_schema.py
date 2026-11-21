import hashlib
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.rebuild_plan_assessment import assess_rebuild_proposal, assess_rebuild_review
from app.rebuild_plan_bound_schema import bound_rebuild_plan_schema
from app.rebuild_plan_errors import InvalidRebuildAssessment
from app.rebuild_scope_policy import rebuild_scope_instructions
from app.source_function_inventory import inventory_digest
from integration.rebuild_plan_fixture import rebuild_proposal, rebuild_review


class RebuildBoundSchemaCases(TestCase):
    def context(self):
        return {
            "page_index": None,
            "source_sha256": "a" * 64,
            "groups": [{"kind": "TEXT", "items": [{"id": "original-text", "kind": "TEXT", "source": "Original"}]}],
            "capabilities": [],
        }

    def test_first_proposal_and_separate_review_receive_the_same_bound_original_reading(self):
        context = self.context()
        image = b"original"
        digest = hashlib.sha256(image).hexdigest()
        asset = {"path": "assets/slide.jpg", "url": "https://site.test/slide.jpg", "sha256": digest}
        binding = {"image_alternatives": [{"path": asset["path"], "file_sha256": digest}]}
        source = {"id": "own-slide", "kind": "MEDIA", "source": {"url": asset["url"]}}
        context.update(page_index=0, prepared_materials={"media": [asset], "interactions": [binding]})
        context["visual_evidence"] = [{"bytes": len(image), "sha256": digest}]
        context["groups"] = [{"kind": "MEDIA", "items": [source]}]
        context["scope_policy_sha256"] = inventory_digest(rebuild_scope_instructions(context))
        words = [{"path": asset["path"], "texts": ["aditec gmbh"], "uncertain": False}]
        plan = rebuild_proposal(context)
        with (
            patch("app.rebuild_plan_assessment.read_original_image_words") as reader,
            patch("app.rebuild_plan_assessment.assess_source_functions", side_effect=[plan, rebuild_review()]) as assessor,
        ):
            result = assess_rebuild_proposal(context, [image], original_readings=words)
            review = assess_rebuild_review(context, result, [image], original_readings=words)
        reader.assert_not_called()
        for call in assessor.call_args_list:
            self.assertEqual(call.args[0]["independent_original_image_readings"], words)
            self.assertTrue(call.args[0]["required_image_inspection"])
        self.assertFalse(review["information_preserved"])
        self.assertIn("aditec gmbh", review["findings"][0]["reason"])

    def test_actual_proposal_receives_empty_inventory_bounds_without_polluting_unrelated_identifier_fields(self):
        context = self.context()
        before = deepcopy(context)
        with patch(
            "app.rebuild_plan_assessment.assess_source_functions", side_effect=lambda prompt, schema, images: rebuild_proposal(context)
        ) as model:
            plan = assess_rebuild_proposal(context)
        schema = model.call_args.args[1]["properties"]
        self.assertEqual(plan["capabilities"], [])
        self.assertEqual(schema["page_index"]["enum"], [None])
        self.assertEqual(schema["groups"]["items"]["properties"]["kind"]["enum"], ["TEXT"])
        for field in ["capabilities", "findings"]:
            self.assertEqual((schema[field]["minItems"], schema[field]["maxItems"]), (0, 0))
        self.assertNotIn("enum", schema["overrides"]["items"]["properties"]["id"])
        self.assertNotIn("enum", schema["findings"]["items"]["properties"]["evidence"]["items"])
        self.assertEqual(context, before)
        self.assertEqual(model.call_count, 1)

    def test_original_identifiers_are_bound_and_foreign_model_decisions_still_fail_semantic_validation(self):
        context = self.context()
        context["capabilities"] = [{"id": "p0:control0", "kind": "CONTROL", "source": {}, "original_positions": ["original-text"]}]
        context["groups"].append({"kind": "FINDING", "items": [{"id": "actual-finding", "kind": "FINDING", "source": "Befund"}]})
        schema = bound_rebuild_plan_schema(context)["properties"]
        self.assertEqual(schema["capabilities"]["items"]["properties"]["id"]["enum"], ["p0:control0"])
        self.assertEqual(schema["findings"]["items"]["properties"]["id"]["enum"], ["actual-finding"])
        self.assertEqual((schema["findings"]["minItems"], schema["findings"]["maxItems"]), (1, 1))
        plan = rebuild_proposal(context)
        plan["capabilities"][0]["id"] = "invented-function"
        with patch("app.rebuild_plan_assessment.assess_source_functions", return_value=plan), self.assertRaises(InvalidRebuildAssessment):
            assess_rebuild_proposal(context)

    def test_large_inventories_keep_exact_cardinality_without_unbounded_enum_expansion_or_relaxed_limits(self):
        context = self.context()
        context["groups"] = [{"kind": "FINDING", "items": [{"id": f"finding-{index}"} for index in range(850)]}]
        schema = bound_rebuild_plan_schema(context)["properties"]
        self.assertEqual((schema["findings"]["minItems"], schema["findings"]["maxItems"]), (850, 850))
        self.assertNotIn("enum", schema["findings"]["items"]["properties"]["id"])
        context["capabilities"] = [{"id": f"p0:control{index}"} for index in range(601)]
        with self.assertRaisesRegex(ValueError, "überschreitet"):
            bound_rebuild_plan_schema(context)

    def test_large_proposal_resolves_numbered_findings_and_preserves_its_original_context(self):
        context = self.context()
        findings = [{"id": f"finding-{index:064x}", "kind": "FINDING", "source": "Befund"} for index in range(32)]
        context["groups"].append({"kind": "FINDING", "items": findings})
        before = deepcopy(context)
        canonical = rebuild_proposal(context)
        canonical["overrides"] = [{"id": "original-text", **{k: v for k, v in canonical["groups"][0].items() if k != "kind"}}]
        wire = deepcopy(canonical)
        wire["overrides"][0]["id"] = 0
        for index, entry in enumerate(wire["findings"], 1):
            entry.update(id=index, evidence=[0, index])
            canonical["findings"][index - 1]["evidence"] = ["original-text", findings[index - 1]["id"]]
        invalid = deepcopy(wire)
        invalid["findings"][0]["evidence"] = [False]
        with patch("app.rebuild_plan_assessment.assess_source_functions", side_effect=[invalid, wire]) as model:
            self.assertEqual(assess_rebuild_proposal(context), canonical)
        prompt, schema, _ = model.call_args.args
        self.assertEqual(prompt["validation_feedback"]["previous_response"], invalid)
        self.assertEqual(schema["properties"]["findings"]["items"]["properties"]["id"]["enum"], list(range(1, 33)))
        items = [item for group in prompt["original"]["groups"] for item in group["items"]]
        self.assertEqual([item["position_index"] for item in items], list(range(33)))
        self.assertEqual(context, before)

    def test_complete_long_passages_survive_and_clipped_legacy_prose_prevents_approval(self):
        context = self.context()
        proposal = rebuild_proposal(context)
        sentence = "Alle gerichteten Übergänge im Panorama einschließlich der eigenen Rückwege erhalten. "
        proposal["layout"] = (sentence * 23).strip()
        self.assertGreater(len(proposal["layout"]), 1600)
        with patch("app.rebuild_plan_assessment.assess_source_functions", return_value=proposal) as model:
            self.assertEqual(assess_rebuild_proposal(context)["layout"], proposal["layout"])
        self.assertNotIn("maxLength", model.call_args.args[1]["properties"]["layout"])
        with patch("app.rebuild_plan_assessment.assess_source_functions", return_value=rebuild_review()):
            self.assertFalse(assess_rebuild_review(context, proposal)["findings"])
            proposal["layout"] = proposal["layout"][:1599] + "\u00ad"
            review = assess_rebuild_review(context, proposal)
        self.assertTrue(review["uncertain"])
        self.assertEqual([item["subject"] for item in review["findings"]], ["plan.layout"])
