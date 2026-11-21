import json
from unittest import TestCase

from app.source_javascript_literals import javascript_data_calls, javascript_data_literal


class JavascriptLiteralCases(TestCase):
    def test_original_sparse_arrays_unicode_strings_static_keys_and_trailing_commas_preserve_their_actual_data(self):
        value = javascript_data_literal("{dataid:'sitemap',idx:{pid:0,id:1},data:[[-1,0,'Русский','../home',,,,1,],],ready:true,n:null,}")
        self.assertEqual(value["data"][0], [-1, 0, "Русский", "../home", None, None, None, 1])
        self.assertEqual(value["idx"], {"pid": 0, "id": 1})
        self.assertTrue(value["ready"])
        self.assertIsNone(value["n"])
        self.assertEqual(javascript_data_literal(json.dumps(value)), value)
        self.assertEqual(javascript_data_calls("Cms4d.Nav.Data.AddDOM({data:[1,2]});", "Cms4d.Nav.Data.AddDOM"), [{"data": [1, 2]}])

    def test_executable_computed_duplicate_deep_or_unbounded_source_never_becomes_a_prepared_static_navigation(self):
        for text in ["fn()", "{a:process.exit()}", "{a:1,a:2}", "{[fn()]:1}", "[...original]", "[1+2]", "{__proto__:{}}", "1e999"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                javascript_data_literal(text)
        for text in ["[" * 34 + "0" + "]" * 34, "[" + "," * 8193 + "]", " " * 1048577]:
            with self.subTest(size=len(text)), self.assertRaises(ValueError):
                javascript_data_literal(text)
        with self.assertRaises(ValueError):
            javascript_data_calls("Cms4d.Nav.Data.AddDOM({data:[]},execute());", "Cms4d.Nav.Data.AddDOM")
