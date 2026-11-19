import json
from copy import deepcopy
from unittest import TestCase

from app.generation_scope import batch_context, generation_batch_bytes
from app.source_brief import compact_source, expanded_source, repair_source
from app.source_generation_hints import generation_text_hints


class GenerationGroupingCases(TestCase):
    def test_repair_hints_resolve_shared_original_media_and_scripts_before_compacting_again(self):
        state = self.state()
        media = {"url": "https://own.example.invalid/original-image.png", "kind": "img", "alt": "Original information"}
        for page in state["source"]["pages"]:
            page["media"] = [dict(media)]
        original = deepcopy(state)
        compact = repair_source(state["source"], {"issues": [{"source_page": 0}]})
        self.assertIn("source_ref", compact["pages"][0]["media"][0])
        expanded = expanded_source(compact)
        pages = [generation_text_hints(state, page, index) for index, page in enumerate(expanded["pages"])]
        result = expanded_source(compact_source({**expanded, "pages": pages}))
        self.assertEqual([page["media"] for page in result["pages"]], [[media]] * 6)
        self.assertEqual([page["scripts"] for page in result["pages"]], [page["scripts"] for page in state["source"]["pages"]])
        self.assertEqual(state, original)

    def state(self):
        pages = []
        for index in range(6):
            pages.append(
                {
                    "url": f"https://own.example.invalid/{index}",
                    "text": [f"Original paragraph {index}"],
                    "language": "de" if index % 2 else "en",
                    "links": [],
                    "media": [],
                    "forms": [],
                    "interactive_elements": [],
                    "scripts": [{"url": "https://own.example.invalid/library.js", "text": "a" * 70000}],
                }
            )
        return {"source": {"source_url": pages[0]["url"], "pages": pages}, "generation_strategy": "SOURCE_REFERENCES", "text_section_policy": 2}

    def test_compact_batch_grouping_preserves_every_original_page_language_and_shared_value(self):
        state = self.state()
        original = deepcopy(state)
        self.assertEqual(batch_context(state)["end"], 1)
        context = batch_context({**state, "generation_batch_policy": 2})
        self.assertEqual(context["end"], 6)
        selected = [generation_text_hints(state, page, index) for index, page in enumerate(state["source"]["pages"])]
        compact = compact_source({**state["source"], "pages": selected})
        self.assertLessEqual(len(json.dumps(compact).encode()), generation_batch_bytes)
        for page, expected in zip(compact["pages"], selected, strict=True):
            expanded = {**page, "scripts": [compact["shared_values"][entry["source_ref"]] for entry in page["scripts"]]}
            self.assertEqual(expanded, expected)
        self.assertEqual(context["paths"], ["index.html", *[f"pages/page-{index + 1}.html" for index in range(1, 6)]])
        self.assertEqual(state, original)

    def test_compact_batch_grouping_keeps_distinct_source_limits_resume_and_adaptive_reduction(self):
        state = {**self.state(), "generation_batch_policy": 2}
        for index, page in enumerate(state["source"]["pages"]):
            page["scripts"][0]["text"] += str(index)
        self.assertEqual(batch_context(state)["end"], 1)
        shared = {**self.state(), "generation_batch_policy": 2, "generation_next_page": 2, "generation_batch_limit": 2}
        context = batch_context(shared)
        self.assertEqual((context["start"], context["end"]), (2, 4))
        self.assertEqual(context["paths"], ["pages/page-3.html", "pages/page-4.html"])
        for policy in [True, 1, "2", [], 3]:
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                batch_context({**state, "generation_batch_policy": policy})
