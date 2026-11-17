import unittest
from copy import deepcopy
from unittest.mock import patch

from app.source_http import SourceUnavailable
from app.source_scripts import collect_scripts
from app.source_styles import collect_styles


class SourceResourceCases(unittest.TestCase):
    def test_script_collection_preserves_inline_and_external_and_reuses_same_origin_cache(self):
        page = {
            "url": "https://own.example.invalid/",
            "scripts": [
                {"url": None, "text": " own() "},
                {"url": None, "text": " "},
                {"url": "https://foreign.example.invalid/x.js", "text": ""},
                {"url": "https://own.example.invalid/a.js#first", "text": ""},
                {"url": "https://own.example.invalid/a.js#second", "text": ""},
            ],
        }
        cache = {}
        with (
            patch("app.source_scripts.fetch_public", return_value=("https://own.example.invalid/a.js", "text/javascript", b"own()")) as fetch,
            patch("app.source_scripts.time.monotonic", return_value=10),
        ):
            collect_scripts(page, 100, cache)
            repeated = {"url": page["url"], "scripts": [{"url": "https://own.example.invalid/a.js", "text": ""}]}
            collect_scripts(repeated, 100, cache)
        self.assertEqual(len(page["scripts"]), 3)
        self.assertEqual(page["scripts"][0], {"url": None, "text": " own() ", "external": False})
        self.assertEqual(page["scripts"][1]["external"], True)
        self.assertEqual(page["scripts"][2]["text"], "own()")
        self.assertEqual(repeated["scripts"], [{"url": "https://own.example.invalid/a.js", "text": None, "external": False, "shared": True}])
        fetch.assert_called_once_with("https://own.example.invalid/a.js", maximum_bytes=256 * 1024, timeout=15, allow_gzip=True)
        for content in ['const label = "Schließen";'.encode(), 'const label = "Schließen";'.encode("cp1252")]:
            page = {"url": "https://own.example.invalid/", "scripts": [{"url": "https://own.example.invalid/a.js", "text": ""}]}
            with patch("app.source_scripts.fetch_public", return_value=("https://own.example.invalid/a.js", "text/javascript", content)):
                collect_scripts(page, float("inf"), {})
            self.assertEqual(page["scripts"][0]["text"], 'const label = "Schließen";')

    def test_script_collection_rejects_origin_mime_encoding_count_deadline_and_aggregate_overflow(self):
        url = "https://own.example.invalid/a.js"
        for final, mime, content in [
            ("https://foreign.example.invalid/a.js", "text/javascript", b"own()"),
            (url, "text/html", b"own()"),
            (url, "text/javascript; charset=utf-8", b"\xff"),
            (url, "text/javascript; charset=invalid", b"own()"),
        ]:
            page = {"url": "https://own.example.invalid/", "scripts": [{"url": url, "text": ""}]}
            original = deepcopy(page)
            with (
                patch("app.source_scripts.fetch_public", return_value=(final, mime, content)),
                self.subTest(mime=mime, final=final),
                self.assertRaises(SourceUnavailable),
            ):
                collect_scripts(page, float("inf"), {})
            self.assertEqual(page, original)
        for count, deadline in [(32, float("inf")), (0, 0)]:
            page = {"url": "https://own.example.invalid/", "scripts": [{"url": url, "text": ""}]}
            cache = {str(index): {"text": "own()"} for index in range(count)}
            with patch("app.source_scripts.fetch_public") as fetch:
                with self.subTest(count=count, deadline=deadline), self.assertRaises(SourceUnavailable):
                    collect_scripts(page, deadline, cache)
                fetch.assert_not_called()
        for difference in [-1, 0, 1]:
            page = {"url": "https://own.example.invalid/", "scripts": [{"url": url, "text": ""}]}
            cache = {"previous": {"text": "x" * (512 * 1024 - 1 + difference)}}
            with patch("app.source_scripts.fetch_public", return_value=(url, "application/javascript", b"x")), self.subTest(aggregate=difference):
                if difference > 0:
                    with self.assertRaises(SourceUnavailable):
                        collect_scripts(page, float("inf"), cache)
                else:
                    collect_scripts(page, float("inf"), cache)
                    self.assertEqual(page["scripts"][0]["text"], "x")

    def test_stylesheet_collection_resolves_nested_import_cycles_and_deduplicates_actual_resources(self):
        url = "https://own.example.invalid/css/main.css"
        child = "https://own.example.invalid/css/nested.css"
        responses = {url: b'@import "nested.css"; body{background:url(../own.png)}', child: b'@import "main.css"; x{src:url(../own.woff2)}'}
        page = {"media": [{"url": url, "kind": "stylesheet", "alt": ""}]}
        with patch("app.source_styles.fetch_public", side_effect=lambda address, **options: (address, "text/css", responses[address])) as fetch:
            collect_styles(page, float("inf"), {})
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(
            page["media"],
            [
                {"url": "https://own.example.invalid/own.png", "kind": "css", "alt": ""},
                {"url": "https://own.example.invalid/own.woff2", "kind": "css", "alt": ""},
            ],
        )

    def test_stylesheet_invalid_css_mime_charset_count_and_deadline_never_return_partial_page(self):
        url = "https://own.example.invalid/main.css"
        for mime, content, cache, deadline in [
            ("text/html", b"own", {}, float("inf")),
            ("text/css", b"\xff", {}, float("inf")),
            ("text/css; charset=invalid", b"own", {}, float("inf")),
            ("text/css", b'a{b:url("a" "b")}', {}, float("inf")),
            ("text/css", b"own", {str(index): [] for index in range(32)}, float("inf")),
            ("text/css", b"own", {}, 0),
        ]:
            page = {"media": [{"url": url, "kind": "stylesheet", "alt": ""}]}
            original = deepcopy(page)
            with (
                patch("app.source_styles.fetch_public", return_value=(url, mime, content)),
                self.subTest(mime=mime, deadline=deadline, count=len(cache)),
                self.assertRaises(SourceUnavailable),
            ):
                collect_styles(page, deadline, cache)
            self.assertEqual(page, original)
