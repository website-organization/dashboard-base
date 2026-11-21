from unittest import TestCase

from app.rebuild_word_normalization import normalized_original_words


class RebuildWordNormalizationCases(TestCase):
    def test_year_tracking_preserves_values_without_collapsing_ordinary_number_groups(self):
        for text in ["1 9 8 2 - 2 0 2 2", "1982 – 2022", "1982 - 2022", "1982−2022"]:
            with self.subTest(text=text):
                self.assertEqual(normalized_original_words(text), "1982-2022")
        self.assertNotEqual(normalized_original_words("1983–2022"), "1982-2022")
        self.assertNotEqual(normalized_original_words("1982–2023"), "1982-2022")
        self.assertNotEqual(normalized_original_words("1 2 3 4"), normalized_original_words("1234"))
        self.assertNotEqual(normalized_original_words("12 34"), normalized_original_words("1234"))

    def test_product_spacing_does_not_hide_changed_digits_or_inserted_name_punctuation(self):
        self.assertEqual(normalized_original_words("MKA 120"), normalized_original_words("MKA120"))
        self.assertNotEqual(normalized_original_words("MKA120"), normalized_original_words("MKA121"))
        self.assertNotEqual(normalized_original_words("aditec gmbh"), normalized_original_words("aditec-gmbh"))
