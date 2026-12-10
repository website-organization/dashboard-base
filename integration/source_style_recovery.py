import hashlib
from unittest import TestCase
from unittest.mock import patch

from app.source_http import SourceUnavailable
from app.source_styles import collect_styles
from app.website_capture_findings import capture_findings


class SourceStyleRecoveryCases(TestCase):
    def test_bad_original_stylesheet_does_not_prevent_collecting_images_from_other_stylesheets(self):
        root = "https://own.example.invalid/"
        bad, good = root + "fonts.css", root + "style.css"
        responses = {bad: ("text/html", b"<!doctype html><title>Own fallback page</title>"), good: ("text/css", b"body{background:url(hero.jpg)}")}
        page = {"url": root, "media": [{"url": url, "kind": "stylesheet", "alt": ""} for url in (bad, good)]}
        with (
            patch("app.source_styles.fetch_public", side_effect=lambda url, **kwargs: (url, *responses[url])),
            self.assertRaises(SourceUnavailable) as failure,
        ):
            collect_styles(page, float("inf"), {})
        self.assertIn({"url": root + "hero.jpg", "kind": "css", "alt": ""}, page["media"])
        self.assertIn(bad, str(failure.exception))
        page["capture_errors"] = ["styles: " + str(failure.exception)]
        finding = root + ": " + page["capture_errors"][0]
        state = {
            "source": {"pages": [page], "capture_findings": [finding]},
            "original_resources": {
                "responses": {bad: {"status": "CAPTURED", "sha256": hashlib.sha256(responses[bad][1]).hexdigest(), "content_type": "text/html"}}
            },
        }
        self.assertEqual(capture_findings(state)[0]["classification"], "ORIGINAL_STYLESHEET_UNAVAILABLE")
        page["capture_errors"] = [page["capture_errors"][0] + "; another.css: Website-DNS nicht verfügbar"]
        state["source"]["capture_findings"] = [root + ": " + page["capture_errors"][0]]
        self.assertEqual(capture_findings(state)[0]["status"], "OPEN")
        state["original_resources"]["responses"] = {}
        self.assertEqual(capture_findings(state)[0]["status"], "OPEN")
