import unittest

from app.generation_scope import batch_context, generation_paths
from app.rebuild_scope_policy import rebuild_scope_instructions
from app.source_generation_instructions import source_generation_instructions
from app.test_cases.source_fixtures import source_page


class GenerationLongPageScopeCases(unittest.TestCase):
    def fixture(self):
        pages = []
        for index, count in enumerate([1, 40, 1]):
            content = '<html lang="de"><body>' + "".join("<p>Vollständiger Originalinhalt " + "Wort " * 35 + "</p>" for _ in range(count))
            pages.append(source_page(content + "</body></html>", f"https://own.example.invalid/page-{index}"))
        return {
            "source": {"pages": pages},
            "generation_strategy": "SOURCE_REFERENCES",
            "text_section_policy": 3,
            "generation_batch_policy": 2,
            "generation_next_page": 0,
        }

    def test_long_original_page_is_isolated_from_other_source_pages_but_keeps_all_required_sections(self):
        state = self.fixture()
        self.assertEqual(batch_context(state)["end"], 1)
        own = {**state, "generation_next_page": 1}
        context = batch_context(own)
        self.assertEqual((context["start"], context["end"]), (1, 2))
        self.assertEqual(context["paths"], generation_paths(own, 1, 2))
        self.assertGreater(len(context["paths"]), 1)
        self.assertEqual(batch_context({**state, "generation_next_page": 2})["end"], 3)

    def test_legacy_batch_policy_remains_unchanged_and_the_toc_contract_preserves_navigation_and_frame(self):
        state = self.fixture()
        legacy = {key: value for key, value in state.items() if key != "generation_batch_policy"}
        self.assertEqual(batch_context(legacy)["end"], 3)
        planning = rebuild_scope_instructions({"text_delivery": [{"source_page": 1}]})
        generation = source_generation_instructions({"text_section_policy": 3})
        self.assertIn("kanonischen Einstiegsseite", planning)
        self.assertIn("kanonischen Einstiegsseite", generation)
        self.assertIn("vollständigen Seitenrahmen", planning)
        self.assertIn("Vollständigen geplanten Seitenrahmen", generation)
