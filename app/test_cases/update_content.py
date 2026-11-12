from copy import deepcopy

from app.test_cases.source_fixtures import SourceCase, viewport
from app.update_validation import check_updated_website, message_urls, update_source, website_documents
from app.website_validation import SiteValidationError


class UpdateContentCases(SourceCase):
    def checked_codes(self, source):
        before = deepcopy(source)
        files = self.workspace.files()
        with self.assertRaises(SiteValidationError) as failure:
            check_updated_website(self.workspace, source)
        self.assertEqual(failure.exception.feedback["step"], "update-content")
        self.assertEqual(source, before)
        self.assertEqual(self.workspace.files(), files)
        return [issue["code"] for issue in failure.exception.feedback["issues"]]

    def test_update_request_urls_preserve_explicit_destinations_without_prose_delimiters(self):
        samples = [
            ("", []),
            ("Eigene Änderung ohne Verweis", []),
            ("(https://own.example.invalid/path?q=1).", ["https://own.example.invalid/path?q=1"]),
            ('<http://own.example.invalid/x> "https://own.example.invalid/y"', ["http://own.example.invalid/x", "https://own.example.invalid/y"]),
            ("own+tag@example.invalid", ["mailto:own+tag@example.invalid"]),
            ("mailto:own@example.invalid", ["mailto:own@example.invalid"]),
            ("Anruf +49 (371) 123-4567", ["tel:+493711234567"]),
            ("tel:+493711234567", ["tel:+493711234567"]),
            ("https://own.example.invalid/ https://own.example.invalid/", ["https://own.example.invalid/"]),
            ("javascript:alert(1) data:text/plain,x", []),
        ]
        for request, expected in samples:
            with self.subTest(request=request):
                self.assertEqual(message_urls(request), expected)

    def test_update_source_reads_actual_visible_html_and_keeps_only_http_media_candidates(self):
        self.files(
            {
                "index.html": viewport + "<p>Café</p><div hidden>Verborgen</div>",
                "pages/own.html": viewport + '<h2 id="own">Eigener Text</h2>',
                "style.css": "body{}",
            }
        )
        before = self.workspace.files()
        source = update_source(self.workspace, "https://image.example.invalid/own.png mailto:own@example.invalid")
        self.assertEqual(set(source["documents"]), {"index.html", "pages/own.html"})
        self.assertEqual(source["documents"], website_documents(self.workspace))
        self.assertIn("Café", source["documents"]["index.html"]["text"])
        self.assertEqual(source["documents"]["index.html"]["text"], ["Café"])
        self.assertEqual(source["pages"], [{"media": [{"url": "https://image.example.invalid/own.png"}]}])
        self.assertEqual(source["request_urls"], ["https://image.example.invalid/own.png", "mailto:own@example.invalid"])
        self.assertEqual(self.workspace.files(), before)

    def test_update_links_accept_owned_pages_assets_anchors_and_explicit_new_external_destinations(self):
        self.files({"index.html": viewport + '<a href="https://old.example.invalid/">Alt</a>'})
        source = update_source(self.workspace, "https://new.example.invalid/ mailto:own@example.invalid +49 (371) 123-4567")
        destinations = [
            "pages/own.html#ziel",
            "pages/own.html#%C3%B6",
            "folder/",
            "image.png",
            "#TOP",
            "https://old.example.invalid/",
            "https://new.example.invalid/",
            "mailto:own@example.invalid",
            "tel:+493711234567",
        ]
        before = deepcopy(source)
        for destination in destinations:
            with self.subTest(destination=destination):
                self.files(
                    {
                        "index.html": viewport + f'<a href="{destination}">Neu</a>',
                        "pages/own.html": viewport + '<h2 id="ziel">Ziel</h2><h2 id="ö">Unicode</h2>',
                        "folder/index.html": viewport + "Ziel",
                        "image.png": "asset",
                    }
                )
                files = self.workspace.files()
                self.assertEqual(
                    check_updated_website(self.workspace, source),
                    {"update_scope": "PASSED", "local_links": "PASSED", "existing_forms": "PASSED", "viewport": "PASSED"},
                )
                self.assertEqual(self.workspace.files(), files)
                self.assertEqual(source, before)

    def test_update_links_reject_absent_pages_fragments_disallowed_assets_and_unrequested_external_changes(self):
        self.files({"index.html": viewport + "Original"})
        source = update_source(self.workspace, "")
        samples = [
            ("missing.html", "local-link-broken"),
            ("#missing", "local-link-broken"),
            ("own.html#missing", "local-link-broken"),
            ("image.png#missing", "local-link-broken"),
            ("script.ts", "local-link-broken"),
            ("https://website.invalid/own.html", "local-link-broken"),
            ("https://foreign.example.invalid/", "unrequested-external-link"),
            ("mailto:foreign@example.invalid", "unrequested-external-link"),
            ("tel:+49123456", "unrequested-external-link"),
        ]
        for destination, expected in samples:
            with self.subTest(destination=destination):
                self.files(
                    {
                        "index.html": viewport + f'<a href="{destination}">Änderung</a>',
                        "own.html": viewport + "Eigene Seite",
                        "image.png": "asset",
                        "script.ts": "export {};",
                    }
                )
                self.assertEqual(self.checked_codes(source), [expected])

    def test_update_forms_preserve_original_constraints_and_reject_removed_or_unrequested_forms(self):
        original = '<form action="https://form.example.invalid/send" method="post"><input name="own" required></form>'
        self.files({"index.html": viewport + original})
        source = update_source(self.workspace, "")
        self.assertEqual(check_updated_website(self.workspace, source)["existing_forms"], "PASSED")
        for changed, expected in [
            ("", {"existing-form-removed"}),
            (original.replace(" required", ""), {"existing-form-removed", "unrequested-form"}),
            (original.replace('name="own"', 'name="foreign"'), {"existing-form-removed", "unrequested-form"}),
            (original.replace('method="post"', 'method="get"'), {"existing-form-removed", "unrequested-form"}),
            (original + '<form action="/new"><input name="new"></form>', {"unrequested-form"}),
        ]:
            with self.subTest(changed=changed):
                self.files({"index.html": viewport + changed})
                self.assertEqual(set(self.checked_codes(source)), expected)

    def test_update_failure_feedback_is_bounded_and_missing_viewport_never_passes(self):
        self.files({"index.html": viewport + "Original"})
        source = update_source(self.workspace, "")
        for count in [29, 30, 31]:
            with self.subTest(issues=count):
                links = "".join(f'<a href="absent-{index}.html">Fehlt</a>' for index in range(count))
                self.files({"index.html": viewport + links})
                self.assertEqual(self.checked_codes(source), ["local-link-broken"] * min(count, 30))
        self.files({"index.html": "Eigene Seite"})
        self.assertEqual(self.checked_codes(source), ["responsive-viewport-missing"])
