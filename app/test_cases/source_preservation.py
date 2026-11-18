from copy import deepcopy

from app.source_http import SourceUnavailable
from app.source_preservation import check_source_preservation, form_signature, normalized_text
from app.source_routes import page_routes, routed_address
from app.test_cases.source_fixtures import SourceCase, source_page, viewport
from app.website_validation import SiteValidationError


class SourcePreservationCases(SourceCase):
    def test_each_page_requires_its_own_declared_language_without_changing_legacy_snapshots(self):
        first = source_page('<html lang="de"><p>Deutsch</p></html>')
        second = source_page('<html lang="fr"><p>Français</p></html>', "https://own-source.example.invalid/fr")
        source = {"pages": [first, second]}
        original = deepcopy(source)
        for language in ["", 'lang="en"']:
            with self.subTest(language=language):
                self.files(
                    {"index.html": viewport + f"<html {language}>Deutsch</html>", "pages/page-2.html": viewport + '<html lang="fr">Français</html>'}
                )
                self.assertEqual(self.issue_codes(source), ["original-language-changed"])
        self.files({"index.html": viewport + '<html lang="DE">Deutsch</html>', "pages/page-2.html": viewport + '<html lang="fr">Français</html>'})
        self.assertEqual(check_source_preservation(self.workspace, source)["original_text"], "PASSED")
        self.assertEqual(source, original)

    def test_source_normalization_preserves_unicode_and_is_idempotent(self):
        for original, expected in [("  Eigene\n\tInhalte  ", "Eigene Inhalte"), ("Cafe\u0301\u00a0Ａ", "Café A"), ("", "")]:
            with self.subTest(original=original):
                self.assertEqual(normalized_text(original), expected)
                self.assertEqual(normalized_text(normalized_text(original)), expected)
        source = {"pages": [source_page("<p>Café Ａ</p>")]}
        self.files({"index.html": viewport + "<p>Cafe\u0301\n A</p>", "style.css": "body {}"})
        self.assertEqual(check_source_preservation(self.workspace, source)["form_submission"], "NOT_REQUIRED")

    def test_language_switch_must_work_from_its_own_page_even_when_target_exists_elsewhere(self):
        first = source_page('<html lang="de"><a href="/en">English</a></html>')
        second = source_page('<html lang="en"><p>English</p></html>', "https://own-source.example.invalid/en")
        source = {"pages": [first, second]}
        german = viewport + '<html lang="de"><a href="index.html">English</a></html>'
        english = viewport + '<html lang="en"><a href="page-2.html">English</a></html>'
        self.files({"index.html": german, "pages/page-2.html": english})
        self.assertEqual(self.issue_codes(source), ["original-link-missing", "original-language-link-changed"])
        self.files({"index.html": german.replace('href="index.html"', 'href="pages/page-2.html"'), "pages/page-2.html": english})
        self.assertEqual(check_source_preservation(self.workspace, source)["original_links"], "PASSED")

    def test_source_routes_bind_redirect_aliases_and_fragments_without_mutation(self):
        first = source_page('<a href="https://own-source.example.invalid/contact#address">Kontakt</a>')
        second = source_page('<h2 id="address">Anschrift</h2>', "https://own-source.example.invalid/contact")
        second["aliases"] = ["https://own-source.example.invalid/old-contact#ignored"]
        source = {"pages": [first, second]}
        original = deepcopy(source)
        routes = page_routes(source)
        self.assertEqual(routes[second["aliases"][0].split("#")[0]], "pages/page-2.html")
        self.assertEqual(routed_address(second["aliases"][0], routes), "https://website.invalid/pages/page-2.html#ignored")
        self.assertEqual(routed_address("tel:+4912345", routes), "tel:+4912345")
        self.files({"index.html": viewport + '<a href="pages/page-2.html#address">Kontakt</a>', "pages/page-2.html": viewport + second["text"][0]})
        self.assertIn("local-link-broken", self.issue_codes(source))
        self.files(
            {
                "index.html": viewport + '<a href="pages/page-2.html#address">Kontakt</a>',
                "pages/page-2.html": viewport + '<h2 id="address">Anschrift</h2>',
            }
        )
        self.assertEqual(check_source_preservation(self.workspace, source)["original_links"], "PASSED")
        self.assertEqual(source, original)
        second["aliases"].append(first["url"])
        with self.assertRaises(SourceUnavailable):
            page_routes(source)

    def test_hidden_and_script_content_cannot_replace_visible_original_text(self):
        source = {"pages": [source_page("<p>Eigener sichtbarer Inhalt</p>")]}
        for hidden in [
            "<script>{}</script>",
            "<style>{}</style>",
            "<template>{}</template>",
            "<section hidden>{}</section>",
            '<section aria-hidden="true">{}</section>',
            '<section style="display:none">{}</section>',
            '<section style="visibility:hidden">{}</section>',
        ]:
            with self.subTest(hidden=hidden):
                self.files({"index.html": viewport + hidden.format("Eigener sichtbarer Inhalt")})
                self.assertIn("original-text-missing", self.issue_codes(source))

    def test_source_pages_text_and_responsive_viewport_are_required(self):
        source = {"pages": [source_page("<p>Start</p>"), source_page("<p>Kontakt</p>", "https://own-source.example.invalid/contact")]}
        self.files({"index.html": "<p>Start</p>"})
        self.assertEqual(set(self.issue_codes(source)), {"original-page-missing", "original-text-missing", "responsive-viewport-missing"})
        for meta in ["", '<meta name="viewport" content="width=1200">', '<meta name="viewport" content="initial-scale=1">']:
            with self.subTest(viewport=meta):
                self.files({"index.html": meta + "Start", "pages/page-2.html": viewport + "Kontakt"})
                self.assertEqual(self.issue_codes(source), ["responsive-viewport-missing"])

    def test_links_require_existing_local_destinations_and_permitted_external_targets(self):
        source = {"pages": [source_page('<p>Start</p><a href="https://own-external.example.invalid/">Extern</a>')]}
        base = viewport + '<p id="ä">Start</p><a href="https://own-external.example.invalid/">Extern</a>'
        for link, expected in [
            ("#%C3%A4", None),
            ("#TOP", None),
            ("index.html", None),
            ("/", None),
            ("#missing", "local-link-broken"),
            ("missing/", "local-link-broken"),
            ("https://website.invalid/index.html", "invalid-local-host"),
            ("//website.invalid/index.html", "invalid-local-host"),
            ("https://foreign.example.invalid/", "unexpected-external-link"),
        ]:
            with self.subTest(link=link):
                self.files({"index.html": base + f'<a href="{link}">Zusatz</a>'})
                if expected:
                    self.assertIn(expected, self.issue_codes(source))
                else:
                    self.assertEqual(check_source_preservation(self.workspace, source)["original_links"], "PASSED")
        self.files({"index.html": viewport + "Start Extern"})
        self.assertEqual(self.issue_codes(source), ["original-link-missing"])

    def test_forms_keep_action_constraints_and_values_but_do_not_claim_submission(self):
        first = '<input name="email" type="email" required maxlength="80">'
        second = '<input name="choice" type="checkbox" value="yes" checked>'
        form = '<form action="https://own-source.example.invalid/send" method="post">' + first + second + "</form>"
        source = {"pages": [source_page(form)]}
        original = deepcopy(source)
        changed = deepcopy(source["pages"][0]["forms"][0])
        changed["fields"].reverse()
        self.assertEqual(form_signature(changed), form_signature(source["pages"][0]["forms"][0]))
        self.files({"index.html": viewport + form.replace(first + second, second + first)})
        result = check_source_preservation(self.workspace, source)
        self.assertEqual((result["original_forms"], result["form_submission"]), ("PASSED", "PENDING"))
        for old, replacement in [("/send", "/other"), ('method="post"', 'method="get"'), (" required", ""), ("80", "81"), ("checked", "")]:
            with self.subTest(change=old):
                self.files({"index.html": viewport + form.replace(old, replacement)})
                self.assertEqual(set(self.issue_codes(source)), {"original-form-changed", "unexpected-form"})
        self.assertEqual(source, original)

    def test_new_forms_and_bounded_failure_feedback_remain_visible(self):
        source = {"pages": [source_page("<p>Start</p>")]}
        self.files({"index.html": viewport + 'Start<form action="https://own-source.example.invalid/send"><input name="own"></form>'})
        self.assertEqual(self.issue_codes(source), ["unexpected-form"])
        source = {"pages": [source_page("".join(f"<p>Eigener fehlender Inhalt {index}</p>" for index in range(40)))]}
        self.files({"index.html": viewport})
        with self.assertRaises(SiteValidationError) as failure:
            check_source_preservation(self.workspace, source)
        self.assertEqual([issue["code"] for issue in failure.exception.feedback["issues"]], ["original-text-missing"] * 30)
        self.assertEqual(failure.exception.feedback["issue_count"], 40)
        self.assertEqual(failure.exception.feedback["omitted_issues"], 10)
