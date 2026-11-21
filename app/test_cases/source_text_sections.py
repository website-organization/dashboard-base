from copy import deepcopy
from html import escape

from app.agent_protocol import parse_response
from app.generation_scope import batch_context, retryable_generation_failure
from app.source_generation_hints import generation_text_hints
from app.source_linked_text_groups import linked_text_groups
from app.source_preservation import check_source_preservation
from app.source_text_references import source_text_hints
from app.test_cases.source_fixtures import SourceCase, source_page, viewport


class SourceTextSectionCases(SourceCase):
    def test_product_links_with_one_destination_and_unambiguous_original_text_move_together(self):
        page = source_page(
            "<div class='product'><a href='/p'><img src='/p.jpg'></a><h3><a href='/p'>MD 12</a></h3>"
            "<a href='/p'>Digitales Eingangsmodul</a><a href='/p'>Details</a></div>"
        )
        page["text"] = [*(f"Absatz {i}" for i in range(59)), *page["text"]]
        groups = linked_text_groups(page)
        self.assertEqual(groups, [[59, 62]])
        hints = generation_text_hints({"text_section_policy": 3}, page, 0)
        self.assertEqual([(s["start"], s["end"]) for s in hints["text_sections"]], [(0, 59), (59, 62)])
        self.assertEqual(linked_text_groups({**page, "text": [*page["text"], *page["text"][-3:]]}), [])
        page["interactive_elements"][-1]["attributes"]["href"] = "/anderes-ziel"
        self.assertEqual(linked_text_groups(page), [])

    def test_new_sections_reserve_paragraph_markup_and_layout_without_changing_saved_legacy_sections(self):
        paragraphs = [f"Eigener kurzer Absatz {index}" for index in range(65)]
        paragraphs.extend(f"Langer Absatz {index}: " + "Eigene <Daten> & Wörter " * 20 for index in range(5))
        page = source_page("".join("<p>" + escape(value) + "</p>" for value in paragraphs))
        page["aliases"] = [page["url"]]
        source = {"source_url": page["url"], "pages": [page]}
        original = deepcopy(source)
        legacy = {"source": source, "generation_strategy": "SOURCE_REFERENCES", "text_section_policy": 1}
        current = {**legacy, "text_section_policy": 2}
        hints = source_text_hints(page, 0, paragraph_markup=True)
        paths = batch_context(current)["paths"]
        self.assertEqual(paths, [section["path"] for section in hints["text_sections"]])
        self.assertGreater(len(paths), len(batch_context(legacy)["paths"]))
        self.assertEqual(batch_context(legacy)["paths"], [section["path"] for section in source_text_hints(page, 0)["text_sections"]])
        current["validation_error"] = {"step": "agent-output", "issues": [], "generation_batch": batch_context(current)}
        self.assertTrue(retryable_generation_failure(current))
        pages = {}
        for section in hints["text_sections"]:
            self.assertLessEqual(section["expanded_lines"], 90)
            header = ["<!doctype html>", '<html lang="de">', "<head>", viewport, "</head>", '<body id="top">', "<header>"]
            header.extend('<a href="#top">Navigation</a>' for _ in range(40))
            header.extend('<a href="' + path + '">Abschnitt</a>' for path in paths)
            header.extend(["</header>", "<main>"])
            body = ["<p>{{text:0:" + str(index) + "}}</p>" for index in range(section["start"], section["end"])]
            footer = ["</main>", "<footer>Eigene Website</footer>", "</body>", "</html>"]
            self.assertLessEqual(len(header) + len(footer), 60)
            pages[section["path"]] = [*header, *body, *footer]
        response = {"pages": pages, "files": [], "delete": [], "media": [], "templates": []}
        parsed = parse_response(response, "own-source", pages=paths, source=source, routes={page["url"]: "index.html"})
        self.workspace.apply({"files": parsed["files"], "delete": []})
        self.assertEqual(check_source_preservation(self.workspace, source)["original_text"], "PASSED")
        self.assertEqual(source, original)

    def test_compact_new_build_policy_keeps_short_list_together_with_exact_text_and_existing_legacy_paths(self):
        values = [f"Ursprünglicher Listenpunkt {index}" for index in range(55)]
        page = source_page("<ul>" + "".join("<li>" + escape(value) + "</li>" for value in values) + "</ul>")
        page["aliases"] = [page["url"]]
        source = {"source_url": page["url"], "pages": [page]}
        state = {"source": source, "generation_strategy": "SOURCE_REFERENCES", "text_section_policy": 3}
        before = deepcopy(source)
        hints = generation_text_hints(state, page, 0)
        paths = batch_context(state)["paths"]
        self.assertEqual(paths, ["index.html"])
        self.assertEqual(paths, [section["path"] for section in hints["text_sections"]])
        self.assertTrue(hints["compact_text_wrappers"])
        self.assertEqual(hints["text_section_budget"], {"content_lines": 60, "layout_lines": 90})
        self.assertGreater(len(batch_context({**state, "text_section_policy": 2})["paths"]), len(paths))
        header = ["<!doctype html>", '<html lang="de">', "<head>", viewport, "</head>", "<body>", "<main>", "<ul>"]
        body = ["<li>{{text:0:" + str(index) + "}}</li>" for index in range(len(page["text"]))]
        response = {
            "pages": {"index.html": [*header, *body, "</ul>", "</main>", "</body>", "</html>"]},
            "files": [],
            "delete": [],
            "media": [],
            "templates": [],
        }
        parsed = parse_response(response, "own-source", pages=paths, source={**source, "pages": [hints]}, routes={page["url"]: "index.html"})
        self.workspace.apply({"files": parsed["files"], "delete": []})
        self.assertEqual(check_source_preservation(self.workspace, source)["original_text"], "PASSED")
        self.assertLessEqual(len(self.workspace.files()["index.html"].splitlines()), 150)
        self.assertEqual(source, before)
