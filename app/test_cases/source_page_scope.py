from copy import deepcopy

from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import SourceCase, source_page, viewport


class SourcePageScopeCases(SourceCase):
    def test_original_information_links_and_forms_cannot_be_moved_to_an_unrelated_page(self):
        form = '<form action="https://own-source.example.invalid/send" method="post"><input name="email" type="email"></form>'
        content = '<p>Eigene vollständige Information</p><a href="https://outside.example.invalid/">Download</a>' + form
        source = {"pages": [source_page(content), source_page("<p>Andere Seite</p>", "https://own-source.example.invalid/other")]}
        original = deepcopy(source)
        self.files({"index.html": viewport, "pages/page-2.html": viewport + "Andere Seite" + content})
        self.assertEqual(set(self.issue_codes(source)), {"original-text-missing", "original-link-missing", "original-form-changed"})
        self.files({"index.html": viewport + content, "pages/page-2.html": viewport + "Andere Seite"})
        self.assertEqual(check_source_preservation(self.workspace, source)["original_text"], "PASSED")
        self.assertEqual(source, original)

    def test_only_reachable_canonical_sections_can_satisfy_original_page_information(self):
        source = {"pages": [source_page("<p>Eigener langer Inhalt</p>")]}
        section = "index-part-2.html"
        for link, name, passed in [
            ("", section, False),
            ('<a href="foreign.html">Weiter</a>', "foreign.html", False),
            (f'<a href="{section}">Weiter</a>', section, True),
        ]:
            with self.subTest(link=link):
                self.files({"index.html": viewport + link, name: viewport + "Eigener langer Inhalt"})
                if passed:
                    self.assertEqual(check_source_preservation(self.workspace, source)["original_text"], "PASSED")
                else:
                    self.assertIn("original-text-missing", self.issue_codes(source))
        self.files(
            {
                "index.html": viewport + '<a href="index-abschnitt-2.html">Weiter</a>',
                "index-abschnitt-2.html": viewport + '<a href="index-part-3.html">Weiter</a>',
                "index-part-3.html": viewport + 'Eigener langer Inhalt<a href="index-abschnitt-2.html">Zurück</a>',
            }
        )
        self.assertEqual(check_source_preservation(self.workspace, source)["original_text"], "PASSED")
