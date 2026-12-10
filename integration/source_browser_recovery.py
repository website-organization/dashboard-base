import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.job_deferred import JobDeferred
from app.source_audit_page import capture_original_page
from app.source_audit_receipt import OriginalRenderFailure


class SourceBrowserRecoveryCases(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.current = {
            "id": "a" * 32,
            "page_index": 0,
            "expires_at": (datetime.now(UTC) + timedelta(minutes=14)).isoformat(),
        }
        self.state = {
            "current": self.current,
            "source_sha256": "d" * 64,
            "archive": {"sha256": "e" * 64},
            "capture_scope": "FUNCTION_INTENT",
            "attempts": {"0": 1},
            "pages": {},
        }
        self.page = {"url": "https://own.example.invalid/", "document_sha256": "f" * 64}
        self.progress = SimpleNamespace(build_id=123, save=lambda stage, **values: None)
        self.proof = {
            "id": self.current["id"],
            "build_id": 123,
            "page_index": 0,
            "source_sha256": "d" * 64,
            "manifest_sha256": "e" * 64,
            "document_sha256": "f" * 64,
            "checked_at": datetime.now(UTC).isoformat(),
            "status": "FAILED",
            "views": [],
            "error": "ORIGINAL_RENDER_FAILED",
            "diagnostic": "browserContext.close: Target page, context or browser has been closed",
        }

    def capture(self):
        path = self.directory / (self.current["id"] + ".json")
        path.write_text(json.dumps(self.proof))
        with patch("app.source_audit_page.read_function_receipt", return_value=self.proof):
            capture_original_page(self.progress, self.state, {"pages": [self.page]}, 0, self.page, self.directory, self.directory)

    def test_closed_browser_receipt_releases_request_for_one_fresh_attempt_without_claiming_capture(self):
        with self.assertRaises(JobDeferred):
            self.capture()
        self.assertIsNone(self.state["current"])
        self.assertEqual(self.state["attempts"], {"0": 1})
        self.assertEqual(self.state["pages"], {})
        self.assertFalse((self.directory / (self.current["id"] + ".json")).exists())

    def test_second_closed_browser_failure_remains_a_visible_render_failure(self):
        self.state["attempts"]["0"] = 2
        with self.assertRaises(OriginalRenderFailure):
            self.capture()
        self.assertEqual(self.state["current"], self.current)
        self.assertEqual(self.state["pages"], {})

    def test_content_errors_and_foreign_receipts_are_not_retried_as_browser_shutdowns(self):
        self.proof.update(error="ORIGINAL_DOM_TEXT_LIMIT", diagnostic="Original text exceeds its bounded block")
        with self.assertRaises(OriginalRenderFailure):
            self.capture()
        self.proof.update(error="ORIGINAL_RENDER_FAILED", diagnostic="Target page, context or browser has been closed", build_id=124)
        with self.assertRaisesRegex(ValueError, "eigenen Originalbestand"):
            self.capture()
        self.assertEqual(self.state["current"], self.current)
