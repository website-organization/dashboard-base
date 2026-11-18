import unittest
from types import SimpleNamespace

from app.source_document import SourceDocument
from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import source_page
from app.website_validation import SiteValidationError


def textarea_page(value):
    return source_page('<meta name="viewport" content="width=device-width"><form action="/send"><textarea name="own">' + value + "</textarea></form>")


class TextareaValueCases(unittest.TestCase):
    def test_textarea_ignores_exactly_one_initial_line_feed_and_normalizes_browser_line_endings(self):
        for content, expected in [
            ("Own message", "Own message"),
            ("\nOwn message", "Own message"),
            ("\r\nOwn\r\nmessage", "Own\nmessage"),
            ("\rOwn\rmessage", "Own\nmessage"),
            ("\n\nOwn message", "\nOwn message"),
            (" \nOwn message ", " \nOwn message "),
            ("&#10;Own message", "Own message"),
            ("&#13;Own&#13;message", "\nOwn\nmessage"),
            ("Own <b>message</b>", "Own <b>message</b>"),
            ("&amp;lt;", "&lt;"),
            ("\n", ""),
        ]:
            with self.subTest(content=content):
                self.assertEqual(textarea_page(content)["forms"][0]["fields"][0]["value"], expected)

    def test_streamed_textarea_line_endings_keep_second_line_feed_and_nonempty_default(self):
        parser = SourceDocument("https://own-source.example.invalid/")
        for part in ['<form><textarea name="own">', "\r", "\n", "\nOwn", "\r", "\nmessage", "</textarea></form>"]:
            parser.feed(part)
        parser.close()
        self.assertEqual(parser.document()["forms"][0]["fields"][0]["value"], "\nOwn\nmessage")

    def test_preservation_accepts_browser_equivalent_formatting_but_rejects_changed_textarea_values(self):
        source = {"pages": [textarea_page("Own message")]}
        for value, equivalent in [("\nOwn message", True), ("\n\nOwn message", False), (" Own message", False), ("Other message", False)]:
            content = '<meta name="viewport" content="width=device-width"><form action="https://own-source.example.invalid/send">'
            content += '<textarea name="own">' + value + "</textarea></form>"
            workspace = SimpleNamespace(files=lambda body=content: {"index.html": body.encode()})
            with self.subTest(value=value):
                if equivalent:
                    self.assertEqual(check_source_preservation(workspace, source)["original_forms"], "PASSED")
                else:
                    with self.assertRaises(SiteValidationError):
                        check_source_preservation(workspace, source)
