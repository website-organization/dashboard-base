from copy import deepcopy
from unittest import TestCase

from app.rebuild_panorama_facts import original_panorama_facts
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.rebuild_prompt import compact_rebuild_context
from app.rebuild_scope_policy import bound_scope_instructions, rebuild_scope_instructions
from app.source_function_inventory import inventory_digest
from integration.rebuild_plan_fixture import rebuild_proposal


class RebuildPanoramaFactCases(TestCase):
    def source(self):
        scenes = [
            {"faces": [f"face-{index}-{direction}" for direction in range(6)], "hotspots": [{"scene": 0}, {"url": "contact"}]} for index in range(9)
        ]
        for scene in scenes[:8]:
            scene["hotspots"].append({"scene": 1})
        return {"pages": [{"url": "https://own.invalid/", "panoramas": []}, {"url": "https://own.invalid/tour", "panoramas": [{"scenes": scenes}]}]}

    def facts(self):
        source = self.source()
        routes = {source["pages"][0]["url"]: "index.html", source["pages"][1]["url"]: "pages/tour.html"}
        related = [{"page_index": 1, "embedded": True}]
        return original_panorama_facts(source, routes, 0, related)

    def context(self):
        facts = self.facts()
        return {
            "page_index": 0,
            "groups": [{"kind": "TEXT", "items": [{"id": "original-text", "kind": "TEXT", "source": "Original"}]}],
            "capabilities": [{"id": "p0:control0", "kind": "CONTROL", "source": {"embedded_path": "pages/tour.html"}}],
            "available_methods": ["LOCAL_FRAME_WITH_OWN_VERIFIED_PAGE"],
            "panorama_facts": facts,
        }

    def test_original_graph_counts_each_directed_hotspot_without_inventing_reverse_edges_or_counting_information_links(self):
        facts = self.facts()
        self.assertEqual((facts[0]["scenes"], facts[0]["cube_faces"], facts[0]["directed_scene_transitions"]), (9, 54, 17))
        source = self.source()
        routes = {page["url"]: str(index) for index, page in enumerate(source["pages"])}
        self.assertEqual(original_panorama_facts(source, routes, 0, []), [])
        self.assertEqual(original_panorama_facts(source, routes, None, []), original_panorama_facts(source, routes, 1, []))
        self.assertEqual(original_panorama_facts(source, routes, 0, [{"page_index": 1, "embedded": False}]), [])

    def test_known_wrong_transition_total_is_rejected_in_own_overview_and_parent_frame_acceptance(self):
        context = self.context()
        plan = rebuild_proposal(context)
        plan["capabilities"][0]["method"] = "LOCAL_FRAME_WITH_OWN_VERIFIED_PAGE"
        plan["overview"] = "Neun Szenen, 54 Flächen und 17 gerichtete Hotspot-Übergänge erhalten."
        plan["capabilities"][0]["acceptance"] = ["Alle 17 Übergänge bleiben erreichbar."]
        validate_rebuild_plan(plan, context)
        for field in ["overview", "acceptance"]:
            wrong = deepcopy(plan)
            if field == "overview":
                wrong[field] = "Neun Szenen und 18 gerichteten Hotspot-Übergängen übernehmen."
            else:
                wrong["capabilities"][0][field] = ["18 directed transitions remain reachable."]
            with self.assertRaisesRegex(ValueError, "Graph belegt nur: 17"):
                validate_rebuild_plan(wrong, context)
        own = deepcopy(context)
        own["capabilities"][0].update(id="p1:panorama0", kind="PANORAMA", source={})
        own_plan = rebuild_proposal(own)
        own_plan["capabilities"][0]["reason"] = "Der Graph mit 18 Übergängen ist vorbereitet."
        with self.assertRaisesRegex(ValueError, "Graph belegt nur: 17"):
            validate_rebuild_plan(own_plan, own)
        for claim in ["18 gerichtete Szenenübergänge", "18 Szenen-Übergänge", "18 directed scene transitions"]:
            wrong = deepcopy(plan)
            wrong["overview"] = claim + " sind vorbereitet."
            with self.subTest(claim=claim), self.assertRaisesRegex(ValueError, "Graph belegt nur: 17"):
                validate_rebuild_plan(wrong, context)

    def test_machine_facts_survive_prompt_compaction_and_bind_only_affected_scope_instructions(self):
        context = self.context()
        self.assertEqual(compact_rebuild_context(context)["panorama_facts"], context["panorama_facts"])
        instructions = rebuild_scope_instructions(context)
        self.assertIn("keine automatisch ergänzte Rückverbindung", instructions)
        context["scope_policy_sha256"] = inventory_digest(instructions)
        self.assertEqual(bound_scope_instructions(context), instructions)
        without = {key: value for key, value in context.items() if key not in {"panorama_facts", "scope_policy_sha256"}}
        self.assertEqual(rebuild_scope_instructions(without), "")

    def test_single_scene_without_transitions_still_requires_bound_consistent_frame_and_viewer_planning(self):
        source = self.source()
        source["pages"][1]["panoramas"][0]["scenes"] = [{"faces": [str(index) for index in range(6)], "hotspots": []}]
        routes = {page["url"]: str(index) for index, page in enumerate(source["pages"])}
        facts = original_panorama_facts(source, routes, 0, [{"page_index": 1, "embedded": True}])
        self.assertEqual((facts[0]["scenes"], facts[0]["cube_faces"], facts[0]["directed_scene_transitions"]), (1, 6, 0))
        context = {**self.context(), "panorama_facts": facts}
        rules = rebuild_scope_instructions(context)
        self.assertIn("widersprechende starre", rules)
        self.assertIn("eigene vollständige Medienqualitätsbelege", rules)
        context["scope_policy_sha256"] = inventory_digest(rules)
        self.assertEqual(bound_scope_instructions(context), rules)
        changed = deepcopy(context)
        changed.pop("panorama_facts")
        with self.assertRaises(ValueError):
            bound_scope_instructions(changed)
