from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from app.job_deferred import JobDeferred
from app.source_page_browser import prepare_page_document_browser
from app.source_page_progress import SourcePageCoordinator, SourcePageProgress
from integration.support import IntegrationCase


class SharedPageDocumentCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.parent = SimpleNamespace(build_id=1, payload={}, brief={"source_url": "https://own.example.invalid/"}, state={})
        self.parent.state["source_intent_policy"] = 0
        self.parent.verify = lambda lock=False: None
        self.parent.save = lambda stage, **values: self.parent.state.update(values, stage=stage)
        self.enterContext(patch("app.source_page_goal.page_capture_directory", return_value=self.directory))
        self.coordinator = SourcePageCoordinator(self.parent)
        self.url = "https://own.example.invalid/booklet/"
        image = "https://own.example.invalid/booklet/page.jpg"
        document = {"url": self.url, "status": "FLIP_PDF", "pages": 1, "page_image_candidates": [image], "actions": []}
        archive = {"archive_identity": "a" * 64, "documents": {self.url: document}, "resources": {image: {"sha256": "b" * 64}}}
        self.keys = [self.coordinator.add(f"https://own.example.invalid/page-{index}") for index in range(2)]
        for key in self.keys:
            self.coordinator.goals[key]["state"] = {"linked_booklets": deepcopy(archive)}
        self.coordinator.flush(force=True)

    def finish_browser(self, progress, directory):
        progress.save("SOURCE_RESOURCES", linked_booklet_browser={"pages": {self.url: {"binding": "own-shared-evidence"}}, "complete": True})

    def test_same_booklet_on_two_pages_has_one_browser_capture_and_shared_evidence(self):
        with patch("app.source_page_browser.prepare_booklet_browser", side_effect=self.finish_browser) as browser:
            first = SourcePageProgress(self.coordinator, self.keys[0])
            second = SourcePageProgress(self.coordinator, self.keys[1])
            prepare_page_document_browser(first, self.directory, "booklet")
            prepare_page_document_browser(second, self.directory, "booklet")
        self.assertEqual(browser.call_count, 1)
        self.assertEqual(first.state["linked_booklet_browser"]["pages"], second.state["linked_booklet_browser"]["pages"])

    def test_pending_shared_document_resumes_its_browser_request_after_coordinator_reload(self):
        def wait_browser(progress, directory):
            progress.save("SOURCE_RESOURCES", linked_booklet_browser={"current": {"id": "own-pending-browser"}, "pages": {}})
            raise JobDeferred("SOURCE_AUDIT_PENDING", 3)

        with patch("app.source_page_browser.prepare_booklet_browser", side_effect=wait_browser), self.assertRaises(JobDeferred):
            prepare_page_document_browser(SourcePageProgress(self.coordinator, self.keys[0]), self.directory, "booklet")
        restored = SourcePageCoordinator(self.parent)

        def resume_browser(progress, directory):
            self.assertEqual(progress.state["linked_booklet_browser"]["current"]["id"], "own-pending-browser")
            self.finish_browser(progress, directory)

        with patch("app.source_page_browser.prepare_booklet_browser", side_effect=resume_browser) as browser:
            prepare_page_document_browser(SourcePageProgress(restored, self.keys[1]), self.directory, "booklet")
        self.assertEqual(browser.call_count, 1)
