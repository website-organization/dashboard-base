import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.agent_prompt_snapshot import prompt_snapshot
from app.generation_batches import source_batch
from app.generation_capacity import generation_capacity
from app.generation_scope import batch_context, generation_paths
from app.rebuild_scope_policy import rebuild_scope_instructions
from app.rebuild_source_projection import apply_original_projection
from app.source_function_inventory import inventory_digest
from app.source_generation_instructions import source_generation_instructions
from app.test_cases.source_fixtures import source_page


class GenerationLongPageScopeCases(unittest.TestCase):
    def test_section_repair_receives_existing_parent_and_sibling_html_with_the_damaged_section(self):
        names = ["pages/page-24.html", "pages/page-24-abschnitt-2.html", "pages/page-24-abschnitt-3.html", "pages/page-240.html"]
        workspace = SimpleNamespace(snapshot=lambda: [{"path": name, "content": f"<p>{name}</p>"} for name in names])
        entries = prompt_snapshot(workspace, {"validation_feedback": {"issues": [{"path": names[2]}]}})
        self.assertEqual([entry["path"] for entry in entries if "content" in entry], names[:3])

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

    def test_text_only_visible_in_browser_creates_the_same_sections_in_capacity_batch_and_generator(self):
        state = self.fixture()
        original = state["source"]
        additions = {str(i): {"kind": "TEXT", "source": f"Browsertext {i} " + "Inhalt " * 60} for i in range(40)}
        pages = {str(i): {"text": list(additions) if i == 0 else [], "links": [], "media": [], "interactive_elements": []} for i in range(3)}
        projection = {"values": additions, "pages": pages, "source_sha256": inventory_digest(original)}
        projected = apply_original_projection(original, projection)
        state["rebuild_plan"] = {
            "status": "APPROVED",
            "projection": projection,
            "projection_sha256": inventory_digest(projection),
            "generation_source_sha256": inventory_digest(projected),
        }
        with patch("app.source_generation_hints.rebuild_generation_plan", return_value=None):
            batch = batch_context(state)
            brief = source_batch(SimpleNamespace(state=state, brief={}), batch["start"], batch["end"])
        paths = [s["path"] for s in brief["original_website"]["pages"][0]["text_sections"]]
        self.assertGreater(len(paths), 1)
        self.assertEqual(batch["paths"], paths)
        self.assertEqual(brief["generation_batch"]["paths"], paths)
        self.assertEqual(generation_capacity(state, {})["required_html_files"], len(paths) + len(generation_paths(state, 1, 3)))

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
