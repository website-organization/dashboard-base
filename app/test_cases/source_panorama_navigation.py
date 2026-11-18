from copy import deepcopy
from html import escape

from app.source_document import SourceDocument
from app.source_link_cleanup import normalize_source_links
from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import SourceCase, source_page, viewport
from app.website_validation import SiteValidationError


class SourcePanoramaNavigationCases(SourceCase):
    def test_missing_original_panorama_navigation_is_visible_lossless_bounded_and_idempotent(self):
        address = "https://own-maps.example.invalid/?q=" + "original" * 40 + "&view=street"
        original = source_page('<a href="' + escape(address, quote=True) + '">Anfahrt</a>')
        initial = "https://own-source.example.invalid/original.xml"
        original["panoramas"] = [{"initial": initial, "navigation": [{"url": address, "label": "Anfahrt"}]}]
        source = {"pages": [original]}
        before = deepcopy(source)
        content = "<!doctype html>\n<html><head>\n" + viewport + '\n</head><body data-own="yes">\n<main>Rundgang</main>\n</body></html>'
        self.files({"index.html": content, "unrelated.html": content})
        result = normalize_source_links(self.workspace, source)
        self.assertEqual(result["added_original_panorama_links"], 1)
        self.assertEqual(result["removed_unapproved_links"], 0)
        self.assertEqual(result["files"], ["index.html"])
        self.assertEqual(check_source_preservation(self.workspace, source)["original_links"], "PASSED")
        files = self.workspace.files()
        self.assertEqual(files["unrelated.html"].decode(), content)
        self.assertLessEqual(max(map(len, files["index.html"].decode().splitlines())), 150)
        self.assertIn(('data-panorama-fallback="' + initial + '"').encode(), files["index.html"])
        self.assertEqual(source, before)
        self.assertEqual(normalize_source_links(self.workspace, source)["added_original_panorama_links"], 0)
        self.assertEqual(self.workspace.files(), files)
        crowded = content.replace("<main>", "\n" * (150 - len(content.splitlines())) + "<main>")
        self.assertEqual(len(crowded.splitlines()), 150)
        self.files({"index.html": crowded})
        before_files = self.workspace.files()
        with self.assertRaises(SiteValidationError) as failure:
            normalize_source_links(self.workspace, source)
        issue = failure.exception.feedback["issues"][0]
        self.assertEqual((issue["path"], issue["code"]), ("index.html", "original-navigation-file-limits"))
        self.assertGreater(issue["actual"]["lines"], issue["limits"]["lines"])
        self.assertEqual(self.workspace.files(), before_files)

    def test_generated_addresses_follow_browser_line_break_rules_without_accepting_unsafe_original_addresses(self):
        strict = SourceDocument("https://own-source.example.invalid/")
        generated = SourceDocument("https://own-source.example.invalid/", browser_urls=True)
        address = "https://own-maps.example.invalid/?one=1\n&two=2\r\n&three=3\t"
        self.assertIsNone(strict.address(address))
        self.assertEqual(generated.address(address), "https://own-maps.example.invalid/?one=1&two=2&three=3")
        for value in ["java\nscript:alert(1)", "https://user:pw@example.invalid/", "https://example.invalid/\x00", "https://example.invalid:0/"]:
            with self.subTest(value=value):
                self.assertIsNone(generated.address(value))
        self.files({"index.html": viewport + '<p>Original</p><a href="index.html#absent">Section</a>'})
        with self.assertRaises(SiteValidationError) as failure:
            check_source_preservation(self.workspace, {"pages": [source_page("<p>Original</p>")]})
        self.assertIn(
            {"path": "index.html", "code": "local-link-broken", "link_index": 0, "target_path": "index.html", "fragment": "absent"},
            failure.exception.feedback["issues"],
        )
