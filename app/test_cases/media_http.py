import json
import runpy
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.media_cache import collect_original_media
from app.media_process import MediaHttpUnavailable, MediaUnavailable, collect_public_media
from app.source_http import SourceHttpError
from app.website_validation import SiteValidationError


class MediaHttpCases(unittest.TestCase):
    def test_media_child_http_failure_emits_only_bounded_status_metadata(self):
        from app import media_process

        incoming = SimpleNamespace(buffer=BytesIO(b'{"url":"https://own.example.invalid/icon.ico"}'))
        outgoing = SimpleNamespace(buffer=BytesIO())
        with (
            patch("app.source_http.fetch_public", side_effect=SourceHttpError(404)),
            patch("sys.stdin", incoming),
            patch("sys.stdout", outgoing),
            self.assertRaises(SystemExit) as failure,
        ):
            runpy.run_path(media_process.__file__, run_name="__main__")
        self.assertEqual(failure.exception.code, 2)
        self.assertEqual(json.loads(outgoing.buffer.getvalue()), {"error": "http", "status": 404})

    def test_media_http_status_survives_private_child_protocol_without_body(self):
        for status in [404, 410, 503]:
            process = SimpleNamespace(returncode=2, communicate=Mock(return_value=(json.dumps({"error": "http", "status": status}).encode(), None)))
            with self.subTest(status=status), patch("app.media_process.subprocess.Popen", return_value=process):
                with self.assertRaises(MediaHttpUnavailable) as failure:
                    collect_public_media("https://own.example.invalid/icon.ico")
                self.assertEqual(failure.exception.status, status)

    def test_media_http_protocol_rejects_wrong_fields_status_types_and_oversized_errors(self):
        for payload in [
            b"not-json",
            b'{"error":"http","status":true}',
            b'{"error":"http","status":200}',
            b'{"error":"http","status":"404"}',
            b'{"error":"other","status":404}',
            b'{"error":"http","status":404,"body":"private"}',
            b" " * 257,
        ]:
            process = SimpleNamespace(returncode=2, communicate=Mock(return_value=(payload, None)))
            with self.subTest(payload=payload), patch("app.media_process.subprocess.Popen", return_value=process):
                with self.assertRaises(MediaUnavailable) as failure:
                    collect_public_media("https://own.example.invalid/icon.ico")
                self.assertNotIsInstance(failure.exception, MediaHttpUnavailable)

    def test_missing_original_media_requests_repair_and_server_errors_remain_retryable(self):
        entry = {"path": "assets/favicon.ico", "url": "https://own.example.invalid/favicon.ico"}
        for status in [404, 410, 503]:
            with self.subTest(status=status), patch("app.media_cache.collect_public_media", side_effect=MediaHttpUnavailable(status)):
                expected = SiteValidationError if status in {404, 410} else MediaHttpUnavailable
                with self.assertRaises(expected) as failure:
                    collect_original_media(entry)
                if status in {404, 410}:
                    issue = {"path": entry["path"], "code": "original-media-unavailable", "http_status": status}
                    self.assertEqual(failure.exception.feedback, {"step": "media", "issues": [issue]})
