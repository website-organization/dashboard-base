from copy import deepcopy
from html import escape

from app.agent_protocol import parse_response
from app.generation_scope import batch_context, retryable_generation_failure
from app.source_preservation import check_source_preservation
from app.source_text_references import source_text_hints
from app.test_cases.source_fixtures import SourceCase, source_page, viewport


class SourceTextSectionCases(SourceCase):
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
