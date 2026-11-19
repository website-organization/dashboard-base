from unittest import TestCase

from app.download_filename import response_download_filename
from app.media_process import MediaUnavailable
from app.source_download_urls import source_download_urls


class DownloadFilenameCases(TestCase):
    def test_source_download_inventory_includes_ordinary_pdf_links_and_preserves_distinct_queries(self):
        pdf = "https://own.example.invalid/original.PDF?language=de"
        source = {
            "pages": [
                {
                    "interactive_elements": [{"tag": "a", "attributes": {"href": pdf + "#page=2", "download": "true"}}],
                    "links": [{"url": address} for address in [pdf, pdf + "#page=3", pdf.replace("=de", "=en"), pdf + ".html"]],
                },
                {"links": [{"url": "https://own.example.invalid/second.pdf"}, {"url": "https://own.example.invalid/page"}]},
            ]
        }
        expected = [pdf, pdf.replace("=de", "=en"), pdf + ".html", "https://own.example.invalid/second.pdf"]
        self.assertEqual(source_download_urls(source), expected)

    def test_source_download_inventory_requires_explicit_download_targets_and_never_guesses_file_endpoints(self):
        page = {"links": [{"url": "https://own.example.invalid/file.asp"}]}
        self.assertEqual(source_download_urls({"pages": [page]}), [])
        for attributes in [{"download": "true"}, {"download": "", "href": ""}]:
            page["interactive_elements"] = [{"tag": "a", "attributes": attributes}]
            with self.subTest(attributes=attributes), self.assertRaises(MediaUnavailable):
                source_download_urls({"pages": [page]})

    def test_original_download_names_preserve_spaces_unicode_and_rfc2231_without_invented_fallbacks(self):
        self.assertEqual(response_download_filename('attachment; filename="Safety instructions_en_02.pdf"'), "Safety instructions_en_02.pdf")
        self.assertEqual(response_download_filename("attachment; filename*=UTF-8''Pr%C3%BCfung.pdf"), "Prüfung.pdf")
        self.assertIsNone(response_download_filename("attachment"))
        self.assertIsNone(response_download_filename(""))
        for name in ["Consignes de sécurité_fr_02.pdf", "Einstichfühler-Silikon_Datenblatt_dt_01.pdf", "Prüfung.pdf"]:
            wire_name = name.encode("utf-8").decode("latin-1")
            self.assertEqual(response_download_filename('attachment; filename="' + wire_name + '"'), name)
        self.assertEqual(response_download_filename('attachment; filename="Prüfung.pdf"'), "Prüfung.pdf")

    def test_original_download_names_reject_paths_controls_empty_and_unbounded_headers(self):
        for name in ["", ".", "..", "../original.pdf", "folder/original.pdf", "folder\\original.pdf", "a\x00b.pdf", "x" * 241]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                response_download_filename('attachment; filename="' + name.replace("\\", "\\\\") + '"')
        for value in [None, True, "x" * 8193]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                response_download_filename(value)
