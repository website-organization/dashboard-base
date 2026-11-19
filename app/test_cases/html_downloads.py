import hashlib
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.agent_files import AgentFileError
from app.function_download_files import function_download_files
from app.generation_scope import generation_paths
from app.source_document_downloads import prepare_document_downloads, prepared_document_download
from app.source_function_downloads import source_function_downloads
from app.source_function_inventory import inventory_digest
from app.source_function_plan import prepare_source_function_plans
from app.source_generation_hints import generation_text_hints
from app.source_routes import page_routes
from app.source_text_references import expand_source_text
from app.test_cases.html_download_fixtures import bind_html_download_release, html_download_fixture
from app.test_cases.source_fixtures import source_page, viewport
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_validation import SiteValidationError


class HtmlDownloadCases(WorkspaceCase):
    def test_compact_export_text_and_anchor_references_fit_one_complete_page_and_reject_unsafe_or_unbounded_wrappers(self):
        page = source_page("".join(f"<p>Originalabsatz {index}</p>" for index in range(65)))
        state = {"source": {"pages": [page]}, "text_section_policy": 2, "source_downloads": [{"kind": "HTML_PAGE", "url": page["url"]}]}
        hints = generation_text_hints(state, page, 0)
        self.assertEqual(generation_paths(state, 0, 1), ["index.html"])
        self.assertEqual(hints["text_sections"][0]["expanded_lines"], 65)
        lines = [
            '<a href="#self" id="self" aria-current="page">{{text:0:0}}</a>',
            *[f'<p class="copy">{{{{text:0:{index}}}}}</p>' for index in range(1, 65)],
        ]
        content = "\n".join(["<!doctype html><html><head>", viewport, "</head><body>", *lines, "</body></html>"])
        response = self.change({"index.html": content})
        original = {"pages": [hints]}
        expanded = expand_source_text(response, original, page_routes(original))
        self.workspace.apply(expanded)
        self.assertEqual(len(self.workspace.snapshot()[0]["content"].splitlines()), 69)
        for wrapper in ["{{text:0:0}}", '<p class="' + "x" * 70 + '">{{text:0:0}}</p>', '<p onclick="run()">{{text:0:0}}</p>']:
            with self.subTest(wrapper=wrapper), self.assertRaises(AgentFileError):
                expand_source_text(self.change({"index.html": wrapper}), original, page_routes(original))

    def test_exported_primary_document_cannot_borrow_missing_text_or_links_from_its_separate_sections(self):
        review, _, _ = html_download_fixture(self.workspace)
        entry = review["source_downloads"][0]
        extra = '<p>Weitere Pflichtinfo</p><a href="https://contact.example.invalid/info">Kontakt</a>'
        original = "<h1>Originalinformation</h1>" + extra
        review["source"]["pages"][1] = source_page(original, entry["url"])
        self.workspace.apply(self.change({"pages/page-2-abschnitt-2.html": extra}))
        with self.assertRaises(SiteValidationError) as failure:
            function_download_files(review, self.workspace)
        self.assertEqual(
            {issue["code"] for issue in failure.exception.feedback["issues"]}, {"original-download-text-missing", "original-download-link-missing"}
        )
        target = self.workspace.site / entry["path"]
        target.write_text(target.read_text().replace("</body>", extra + "</body>"))
        self.assertIn(entry["path"], function_download_files(review, self.workspace))

    def test_html_reference_preparation_reads_bounded_headers_once_and_keeps_original_html_out_of_the_workspace(self):
        review, _, _ = html_download_fixture(self.workspace)
        record = review["source_downloads"][0]
        url, path = record["url"], record["path"]
        progress = SimpleNamespace(verify=Mock())
        original = b"<h1>Original document export</h1>"

        def fetch(address, **options):
            self.assertEqual(address, url)
            self.assertEqual(
                {key: value for key, value in options.items() if key != "response_metadata"},
                {"maximum_bytes": 1048576, "timeout": 30, "allow_gzip": True, "html_only": True},
            )
            options["response_metadata"]["content_disposition"] = 'attachment; filename="Original export.html"'
            return url, "text/html; charset=UTF-8", original

        before = self.workspace.fingerprint()
        with patch("app.source_document_downloads.fetch_public", side_effect=fetch) as remote:
            records = prepare_document_downloads(progress, [url], {url: path}, {})
            self.assertEqual(prepare_document_downloads(progress, [url], {url: path}, {url: records[0]}), records)
        remote.assert_called_once()
        self.assertEqual(records[0]["filename"], "Original export.html")
        self.assertEqual(records[0]["source_sha256"], hashlib.sha256(original).hexdigest())
        self.assertTrue(prepared_document_download(records[0], url, {url: path}))
        self.assertFalse(prepared_document_download(records[0], url, {}))
        self.assertEqual(self.workspace.fingerprint(), before)

    def test_html_contract_uses_the_bound_built_document_and_original_name_instead_of_original_or_source_html_bytes(self):
        review, inventory, plan = html_download_fixture(self.workspace)
        path = review["source_downloads"][0]["path"]
        source = review["function_planning"]["download_files"][path]
        built = b"<!doctype html><h1>Originalinformation</h1><link href=../assets/built.css>"
        expected = {"sha256": hashlib.sha256(built).hexdigest(), "bytes": len(built)}
        bind_html_download_release(review, {path: expected})
        contract = source_function_downloads(review, plan, inventory["pages"][0])[0]
        self.assertEqual((contract["sha256"], contract["bytes"], contract["filename"]), (expected["sha256"], expected["bytes"], "true.html"))
        self.assertNotEqual(contract["sha256"], source["sha256"])
        self.assertNotEqual(contract["sha256"], review["source_downloads"][0]["source_sha256"])
        for change in ["unbuilt", "version", "missing_file", "source_tree", "unplanned", "ambiguous_filename"]:
            candidate = deepcopy(review)
            page = inventory["pages"][0]
            if change == "unbuilt":
                candidate.pop("validated_downloads")
            elif change == "version":
                candidate["validated_downloads"]["identity"] = {**candidate["validated_release"], "commit": "f" * 40}
            elif change == "missing_file":
                candidate["validated_downloads"]["files"] = {}
            elif change == "source_tree":
                candidate["source_tree"] = "f" * 40
            elif change == "unplanned":
                candidate["function_planning"]["download_files"] = {}
            else:
                candidate["source"]["pages"][0]["interactive_elements"][0]["attributes"]["download"] = ""
                candidate["source_downloads_source_sha256"] = inventory_digest(candidate["source"])
                page = deepcopy(page)
                page["capabilities"][0]["source"]["attributes"]["download"] = ""
            with self.subTest(change=change), self.assertRaises(ValueError):
                source_function_downloads(candidate, plan, page)

    def test_exported_page_changes_replan_its_inbound_download_without_reusing_browser_results(self):
        review, _, plan = html_download_fixture(self.workspace)
        progress = SimpleNamespace(state=review, brief={"slug": self.workspace.slug}, verify=Mock())
        progress.save = lambda stage, **values: progress.state.update(stage=stage, **values)

        def planning(page, *values):
            return plan if page["source_page"] == 0 else {"capabilities": [], "cases": []}

        with patch("app.source_function_plan.page_function_plan", side_effect=planning):
            first = prepare_source_function_plans(progress, self.workspace)
        path = review["source_downloads"][0]["path"]
        target = self.workspace.site / path
        target.write_text(target.read_text().replace("</body>", "<p>Zusätzliche eigene Information</p></body>"))
        with patch("app.source_function_plan.page_function_plan", side_effect=planning) as callback:
            second = prepare_source_function_plans(progress, self.workspace)
        self.assertEqual(callback.call_count, 2)
        self.assertNotEqual(first["page_inputs"]["0"], second["page_inputs"]["0"])
        self.assertEqual(second["download_files"], function_download_files(review, self.workspace))
        self.assertNotIn("source_functions", review)
