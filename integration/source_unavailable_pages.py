from unittest import TestCase
from unittest.mock import patch

from app.probe_protocol import source_result
from app.source_http import SourceHttpError, SourceUnavailable
from app.source_single_page import collect_single_page, single_page_result
from app.source_unavailable_page import unavailable_page_result
from app.test_cases.source_fixtures import source_page


class SourceUnavailablePageCases(TestCase):
    def test_failed_original_http_and_dns_requests_keep_url_and_reason_as_unavailable_page_data(self):
        url = "https://own.example.invalid/missing"
        for error in [SourceHttpError(404), SourceHttpError(403), SourceHttpError(503), SourceUnavailable("Own DNS failure")]:
            with self.subTest(error=str(error)), patch("app.source_single_page.SourceReader") as reader:
                reader.return_value.__enter__.return_value.read.side_effect = error
                result = collect_single_page(url)
            self.assertTrue(single_page_result(result))
            self.assertEqual(result["pages"], [])
            self.assertEqual(result["unavailable_pages"][0]["url"], url)
            if not isinstance(error, SourceHttpError) or error.status != 404:
                self.assertEqual(result["unavailable_pages"][0]["reason"], str(error))
            page = source_page("<p>Own captured main page</p>")
            page["aliases"] = [page["url"]]
            merged = {"source_url": page["url"], "pages": [page], "unavailable_pages": result["unavailable_pages"]}
            self.assertTrue(source_result(merged))

    def test_internal_parser_errors_are_not_relabelled_as_failed_original_requests(self):
        with patch("app.source_single_page.SourceReader") as reader:
            reader.return_value.__enter__.return_value.read.side_effect = ValueError("Own invalid parser state")
            with self.assertRaises(ValueError):
                collect_single_page("https://own.example.invalid/")

    def test_unavailable_receipts_require_bounded_real_failure_metadata(self):
        url = "https://own.example.invalid/missing"
        for entry in [
            {"url": url, "status": None},
            {"url": url, "status": 503},
            {"url": url, "status": 200, "reason": "Own success is not failure"},
            {"url": url, "status": True, "reason": "Own invalid status type"},
            {"url": url, "status": 503, "reason": "x" * 2001},
        ]:
            with self.subTest(entry=entry):
                self.assertFalse(unavailable_page_result(entry))
