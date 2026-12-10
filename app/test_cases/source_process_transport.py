import signal
import subprocess
from unittest.mock import patch

from app.source_crawl import collect_source
from app.source_http import SourceUnavailable
from app.source_limits import maximum_source_output_bytes, maximum_source_pages
from app.source_process import collect_public_source
from app.test_cases.probe_process_fixtures import ProbeProcessCase
from app.test_cases.source_fixtures import source_page


class SourceProcessTransportCases(ProbeProcessCase):
    module = "app.source_process"

    def setUp(self):
        super().setUp()
        self.page = {**source_page("<title>Own</title><p>Own source</p>", self.url), "aliases": [self.url]}
        self.result = {"source_url": self.url, "pages": [self.page]}
        self.output(self.result)

    def test_source_child_preserves_complete_page_result_and_forwards_only_bounded_request_and_tls_environment(self):
        self.assertEqual(collect_public_source(self.url), self.result)
        self.assert_transport(self.module, {"url": self.url}, None)

    def test_crawl_continues_past_former_total_deadline_with_bounded_individual_requests(self):
        elapsed = [0]

        def document(url, timeout):
            self.assertEqual(timeout, 20)
            elapsed[0] += 60
            index = elapsed[0] // 60
            link = f'<a href="/page-{index}">Weiter</a>' if index < 4 else ""
            return source_page(f"<p>Seite {index}</p>{link}", url)

        with (
            patch("app.source_crawl.source_document", side_effect=document),
            patch("app.source_crawl.time.monotonic", side_effect=lambda: elapsed[0]),
            patch("app.source_reader.enrich_captured_page"),
        ):
            result = collect_source(self.url)
        self.assertEqual(len(result["pages"]), 4)
        self.assertEqual(result["capture_pending"], [])
        self.assertEqual(elapsed[0], 240)

    def test_source_child_rejects_malformed_or_incomplete_snapshot_instead_of_persisting_partial_source(self):
        for value in [
            [],
            None,
            True,
            {"source_url": self.url},
            {**self.result, "extra": True},
            {**self.result, "source_url": None},
            {**self.result, "source_url": ""},
            {**self.result, "pages": []},
            {**self.result, "pages": {}},
            {**self.result, "pages": [None]},
            {**self.result, "pages": [{}]},
            {**self.result, "pages": [{**self.page, "forms": False}]},
            {**self.result, "pages": [{**self.page, "document_sha256": []}]},
            {**self.result, "pages": [{**self.page, "document_sha256": "not-a-digest"}]},
        ]:
            self.output(value)
            with self.subTest(value=value), self.assertRaises(SourceUnavailable):
                collect_public_source(self.url)
        self.output({**self.result, "pages": [{**self.page, "text": []}]})
        self.assertEqual(collect_public_source(self.url)["pages"][0]["text"], [])
        for raw in [b"", b"not-json", b"\xff", b"{}{}"]:
            self.process.communicate.return_value = (raw, None)
            with self.subTest(raw=raw), self.assertRaises(SourceUnavailable):
                collect_public_source(self.url)

    def test_source_child_output_page_count_and_input_deadline_have_exact_independent_limits(self):
        for size in [maximum_source_output_bytes - 1, maximum_source_output_bytes, maximum_source_output_bytes + 1]:
            self.output(self.result, size)
            with self.subTest(bytes=size):
                if size > maximum_source_output_bytes:
                    with self.assertRaises(SourceUnavailable):
                        collect_public_source(self.url)
                else:
                    self.assertEqual(collect_public_source(self.url), self.result)
        for count in [maximum_source_pages - 1, maximum_source_pages, maximum_source_pages + 1]:
            self.output({**self.result, "pages": [self.page] * count})
            with self.subTest(pages=count):
                if count > maximum_source_pages:
                    with self.assertRaises(SourceUnavailable):
                        collect_public_source(self.url)
                else:
                    self.assertEqual(len(collect_public_source(self.url)["pages"]), count)
        self.output(self.result)
        for value in [None, [], False, "x" * 4097]:
            before = self.launch.call_count
            with self.subTest(input_type=type(value).__name__), self.assertRaises(SourceUnavailable):
                collect_public_source(value)
            self.assertEqual(self.launch.call_count, before)
        for length in [4095, 4096]:
            with self.subTest(url_length=length):
                self.assertEqual(collect_public_source("x" * length), self.result)
        for timeout in [False, None, "95", 0, -1, 119.999, 120, 120.001, float("nan"), float("inf")]:
            with self.subTest(timeout=timeout):
                if timeout is not None and (type(timeout) not in {int, float} or not 0 < timeout <= 120):
                    with self.assertRaises(SourceUnavailable):
                        collect_public_source(self.url, timeout)
                else:
                    self.assertEqual(collect_public_source(self.url, timeout), self.result)
        self.process.returncode = 2
        with self.assertRaises(SourceUnavailable):
            collect_public_source(self.url)

    def test_source_child_timeout_and_interrupt_kill_only_own_process_group_and_wait_before_return(self):
        errors = [(subprocess.TimeoutExpired("own", 95), SourceUnavailable), (KeyboardInterrupt(), KeyboardInterrupt), (OSError(), OSError)]
        for error, expected in errors:
            self.process.communicate.side_effect = error
            self.kill.reset_mock()
            self.process.wait.reset_mock()
            with self.subTest(error=type(error).__name__), self.assertRaises(expected):
                collect_public_source(self.url)
            self.kill.assert_called_once_with(self.process.pid, signal.SIGKILL)
            self.process.wait.assert_called_once_with(timeout=5)
