from unittest import TestCase

from app.download_filename import response_download_filename


class DownloadFilenameCases(TestCase):
    def test_original_download_names_preserve_spaces_unicode_and_rfc2231_without_invented_fallbacks(self):
        self.assertEqual(response_download_filename('attachment; filename="Safety instructions_en_02.pdf"'), "Safety instructions_en_02.pdf")
        self.assertEqual(response_download_filename("attachment; filename*=UTF-8''Pr%C3%BCfung.pdf"), "Prüfung.pdf")
        self.assertIsNone(response_download_filename("attachment"))
        self.assertIsNone(response_download_filename(""))

    def test_original_download_names_reject_paths_controls_empty_and_unbounded_headers(self):
        for name in ["", ".", "..", "../original.pdf", "folder/original.pdf", "folder\\original.pdf", "a\x00b.pdf", "x" * 241]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                response_download_filename('attachment; filename="' + name.replace("\\", "\\\\") + '"')
        for value in [None, True, "x" * 8193]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                response_download_filename(value)
