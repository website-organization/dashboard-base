import json
import threading
import time
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from app.agent_workspace import AgentWorkspace
from app.generation_batches import generate_batches, source_batch
from app.generation_scope import generation_batch_size
from app.source_brief import compact_source, repair_source
from app.source_reader import SourceReader
from app.source_routes import page_routes
from app.test_cases.source_fixtures import source_page
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_generation import saved_response


class GenerationBatchCases(WorkspaceCase):
    def test_generation_batch_receives_exact_original_downloads_only_for_its_pages_without_losing_the_global_plan(self):
        source = self.source(2)
        urls = ["https://own.example.invalid/original.pdf", "https://own.example.invalid/file.asp"]
        source["pages"][0]["links"] = [{"url": urls[0], "text": "Original PDF", "absolute": True}]
        source["pages"][1]["interactive_elements"] = [{"tag": "a", "attributes": {"href": urls[1], "download": "true"}}]
        records = [{"url": url, "path": f"assets/download-{index}.pdf", "filename": f"Original {index}.pdf"} for index, url in enumerate(urls)]
        plan = [{"path": entry["path"], "url": entry["url"]} for entry in records]
        state = {"source": source, "source_downloads": records, "media_plan": plan}
        original = deepcopy(state)
        progress = SimpleNamespace(brief={"slug": "own-site"}, state=state)
        for index in range(2):
            brief = source_batch(progress, index, index + 1)
            self.assertEqual(brief["source_downloads"], [records[index]])
            self.assertEqual(brief["media_plan"], plan)
            self.assertEqual(brief["page_routes"], page_routes(source))
        self.assertEqual(state, original)

    def source(self, count):
        pages = []
        for index in range(count):
            url = f"https://own.example.invalid/page-{index}"
            page = source_page(f"<p>Seite {index}</p>", url)
            pages.append({**page, "aliases": [url]})
        return {"source_url": pages[0]["url"], "pages": pages}

    def test_batch_uses_approved_form_backend_without_modifying_frozen_original(self):
        source = self.source(generation_batch_size + 1)
        source["pages"][0]["forms"] = [{"action": "https://own.example.invalid/original", "fields": []}]
        original = deepcopy(source)
        transferred = deepcopy(source)
        transferred["pages"][0]["forms"][0]["action"] = "https://website.invalid/__forms/42/own-contract"
        progress = SimpleNamespace(brief={"slug": "own-site"}, state={"source": source})
        with patch("app.generation_batches.transferred_source", return_value=transferred) as projection:
            brief = source_batch(progress, 0, generation_batch_size)
        projection.assert_called_once_with(progress)
        self.assertEqual(brief["original_website"]["pages"][0]["forms"][0]["action"], transferred["pages"][0]["forms"][0]["action"])
        self.assertEqual(brief["page_routes"], page_routes(original))
        self.assertEqual(source, original)

    def test_generation_batches_resume_from_saved_complete_sections_without_losing_pages(self):
        source = self.source(generation_batch_size * 2 + 1)
        progress = SimpleNamespace(brief={"slug": "own-site"}, state={"source": source, "base_names": ["index.html"]}, verify=lambda: None)

        def save(stage, **values):
            progress.state.update(stage=stage, **values)

        def generate(progress, workspace, brief, feedback):
            return {"files": [{"path": path, "content": "<p>Own page</p>"} for path in brief["generation_batch"]["paths"]], "delete": [], "media": []}

        progress.save = save
        brief = {"generation_batch": {"paths": list(page_routes(source).values())[:generation_batch_size]}}
        initial = generate(progress, None, brief, None)
        with (
            patch("app.generation_batches.requested_changes", side_effect=[initial, RuntimeError("Own interrupted generation")]),
            self.assertRaisesRegex(RuntimeError, "interrupted generation"),
        ):
            generate_batches(progress, self.workspace, saved_response)
        self.assertEqual(progress.state["generation_next_page"], generation_batch_size)
        self.assertEqual(progress.state["stage"], "GENERATING")
        restored = AgentWorkspace(self.directory / "resumed", "own-site")
        restored.apply(deepcopy(progress.state["response"]))
        with patch("app.generation_batches.requested_changes", side_effect=generate) as generated:
            generate_batches(progress, restored, saved_response)
        self.assertEqual(generated.call_count, 2)
        self.assertEqual(progress.state["stage"], "GENERATED")
        self.assertEqual(progress.state["generation_next_page"], len(source["pages"]))
        self.assertEqual(set(restored.files()), set(page_routes(source).values()))

    def test_compact_source_references_are_lossless_and_leave_original_snapshot_unchanged(self):
        source = self.source(3)
        shared = {"url": "https://own.example.invalid/contact", "text": "Eigener gemeinsamer Kontaktlink", "absolute": True}
        for page in source["pages"]:
            page["links"] = [deepcopy(shared)]
        original = deepcopy(source)
        compact = compact_source(source)
        self.assertEqual(len(compact["shared_values"]), 1)
        restored = deepcopy(compact)
        shared_values = restored.pop("shared_values")
        for page in restored["pages"]:
            for field in ["links", "media", "forms", "interactive_elements", "scripts"]:
                page[field] = [shared_values[entry["source_ref"]] if "source_ref" in entry else entry for entry in page[field]]
        self.assertEqual(json.loads(json.dumps(restored)), source)
        self.assertEqual(source, original)

    def test_parallel_source_reader_fetches_four_pages_and_returns_each_owned_result(self):
        barrier = threading.Barrier(4)

        def document(url, timeout):
            self.assertGreater(timeout, 0)
            barrier.wait(timeout=3)
            return {"url": url}

        urls = [f"https://own.example.invalid/{index}" for index in range(4)]
        with SourceReader(document, time.monotonic() + 10, True) as reader:
            for url in urls:
                reader.submit(url)
            self.assertEqual([reader.read(url) for url in urls], [{"url": url} for url in urls])

    def test_repair_source_selects_reported_pages_and_preserves_original_indices(self):
        source = self.source(25)
        original = deepcopy(source)
        result = repair_source(source, {"issues": [{"source_page": 23}, {"path": "pages/page-15.html"}]})
        self.assertEqual([page["source_page_index"] for page in result["pages"]], [14, 23])
        result = repair_source(source, {"issues": [{"path": "pages/page-19-abschnitt-2.html"}, {"path": "pages/page-25-part-12.html"}]})
        self.assertEqual([page["source_page_index"] for page in result["pages"]], [18, 24])
        self.assertEqual(source, original)
        small = self.source(3)
        self.assertEqual(repair_source(small, {"issues": [{"source_page": 2}]}), small)
