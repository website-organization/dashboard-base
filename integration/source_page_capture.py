from collections import defaultdict
from pathlib import Path
from threading import Event, Lock
from types import SimpleNamespace
from unittest.mock import patch

from app.job_deferred import JobDeferred
from app.source_function_inventory import inventory_digest
from app.source_page_capture import prepare_page_capture
from app.test_cases.source_fixtures import source_page
from integration.support import IntegrationCase


class SourcePageCaptureCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.progress = SimpleNamespace(build_id=1, payload={}, brief={"source_url": "https://own.example.invalid/"}, state={})
        self.progress.verify = lambda lock=False: None
        self.progress.save = lambda stage, **values: self.progress.state.update(values, stage=stage)
        self.events = defaultdict(list)
        self.guard = Lock()
        self.browser_waits = True
        self.fast_finished = Event()
        self.enterContext(patch("app.source_page_goal.page_capture_directory", return_value=self.directory))
        self.enterContext(patch("app.source_page_goal.store_source_snapshot", return_value={}))
        self.enterContext(patch("app.source_page_goal.collect_public_source", side_effect=self.read))
        self.enterContext(patch("app.source_page_capture.merge_page_capture"))
        for name in (
            "prepare_missing_umap_backups",
            "prepare_linked_booklets",
            "prepare_model_viewer_documents",
            "prepare_model_assets",
            "prepare_model_labels",
        ):
            self.enterContext(patch("app.source_page_goal." + name))
        self.enterContext(patch("app.source_page_goal.prepare_source_resources", side_effect=lambda progress, directory: self.record(progress, 2)))
        self.enterContext(patch("app.source_page_goal.prepare_page_document_browser", side_effect=self.booklet))
        self.enterContext(patch("app.source_page_goal.prepare_original_audit", side_effect=self.browser))

    def read(self, url, **arguments):
        self.assertTrue(arguments["single_page"])
        links = "".join(f'<a href="/page-{index}">Seite {index}</a>' for index in range(70)) if url.endswith("/") else ""
        page = source_page(f"<p>Original {url}</p>{links}", url)
        page["aliases"] = [url]
        with self.guard:
            self.events[url].append(1)
        return {"source_url": url, "pages": [page], "capture_pending": []}

    def record(self, progress, step):
        url = progress.state["source"]["source_url"]
        with self.guard:
            self.events[url].append(step)

    def booklet(self, progress, directory, kind):
        if kind != "booklet":
            return
        if self.browser_waits:
            raise JobDeferred("SOURCE_AUDIT_PENDING", 3)
        self.record(progress, 3)

    def browser(self, progress):
        self.record(progress, 4)

    def test_each_of_64_active_goals_resumes_its_own_pipeline_without_refetching_completed_steps(self):
        with self.assertRaises(JobDeferred):
            prepare_page_capture(self.progress, SimpleNamespace(root=Path(self.directory)), None)
        goals = self.progress.state["source_page_goals"]
        self.assertEqual(len(goals), 71)
        self.assertEqual(sum(goal["status"] == "DEFERRED" for goal in goals.values()), 64)
        self.assertEqual(sum(goal["status"] == "WAITING" for goal in goals.values()), 7)
        self.assertTrue(all(steps == [1, 2] for steps in self.events.values()))
        self.browser_waits = False
        prepare_page_capture(self.progress, SimpleNamespace(root=Path(self.directory)), None)
        self.assertTrue(all(goal["status"] == "COMPLETED" for goal in self.progress.state["source_page_goals"].values()))
        self.assertEqual(len(self.events), 71)
        self.assertTrue(all(steps == [1, 2, 3, 4] for steps in self.events.values()))
        key = inventory_digest(self.progress.brief["source_url"])
        self.assertEqual(self.progress.state["source_page_goals"][key]["step"], 4)

    def test_subpage_finishes_browser_while_start_page_is_still_securing_its_files(self):
        self.browser_waits = False

        def resources(progress, directory):
            if progress.state["source"]["source_url"].endswith("/"):
                self.assertTrue(self.fast_finished.wait(15))
            self.record(progress, 2)

        def browser(progress):
            self.record(progress, 4)
            if not progress.state["source"]["source_url"].endswith("/"):
                self.fast_finished.set()

        with (
            patch("app.source_page_goal.prepare_source_resources", side_effect=resources),
            patch("app.source_page_goal.prepare_original_audit", side_effect=browser),
        ):
            prepare_page_capture(self.progress, SimpleNamespace(root=Path(self.directory)), None)
        self.assertTrue(self.fast_finished.is_set())
        self.assertTrue(all(steps == [1, 2, 3, 4] for steps in self.events.values()))

    def test_redirect_alias_reuses_the_canonical_page_without_repeating_its_file_and_browser_steps(self):
        self.browser_waits = False
        original_read = self.read
        alias = "https://own.example.invalid/page-0"

        def redirected(url, **arguments):
            source = original_read(url, **arguments)
            if url == alias:
                source["source_url"] = self.progress.brief["source_url"]
                source["pages"][0].update(url=source["source_url"], aliases=[url, source["source_url"]])
            return source

        with patch("app.source_page_goal.collect_public_source", side_effect=redirected):
            prepare_page_capture(self.progress, SimpleNamespace(root=Path(self.directory)), None)
        self.assertEqual(self.events[alias], [1])
        self.assertEqual(len(self.progress.state["source"]["pages"]), 70)
        self.assertIn(alias, self.progress.state["source"]["pages"][0]["aliases"])

    def test_waiting_browser_resumes_before_another_pages_file_capture_returns(self):
        self.browser_waits = False
        fast = "https://own.example.invalid/page-0"

        def resources(progress, directory):
            if progress.state["source"]["source_url"] == self.progress.brief["source_url"]:
                self.assertTrue(self.fast_finished.wait(15), "Die Browserantwort muss vor Ende der langsamen Dateierfassung verarbeitet werden")
            self.record(progress, 2)

        def browser(progress):
            self.record(progress, 4)
            if progress.state["source"]["source_url"] == fast:
                if self.events[fast].count(4) == 1:
                    raise JobDeferred("SOURCE_AUDIT_PENDING", 1)
                self.fast_finished.set()

        with (
            patch("app.source_page_goal.prepare_source_resources", side_effect=resources),
            patch("app.source_page_goal.prepare_original_audit", side_effect=browser),
        ):
            prepare_page_capture(self.progress, SimpleNamespace(root=Path(self.directory)), None)
        self.assertTrue(self.fast_finished.is_set())
        self.assertEqual(self.events[fast], [1, 2, 3, 4, 4])
        self.assertTrue(all(goal["status"] == "COMPLETED" for goal in self.progress.state["source_page_goals"].values()))
