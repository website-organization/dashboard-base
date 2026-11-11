import unittest
from copy import deepcopy

from app.portal_questions import reply_identifier
from app.portal_updates import portal_digest
from app.portal_validation import validated_prompt, validated_request_key


class PortalValueCases(unittest.TestCase):
    def test_prompt_normalization_and_exact_length_boundaries(self):
        for value in ["x", "x" * 11999, "x" * 12000, "Grüße 👋\nZweite Zeile\tText", "  Own change  "]:
            with self.subTest(length=len(value)):
                self.assertEqual(validated_prompt(value), value.strip())
        self.assertEqual(validated_prompt(None, attachment_reply=True), "Der angeforderte Anhang ist beigefügt.")
        self.assertEqual(validated_prompt("", attachment_reply=True), "Der angeforderte Anhang ist beigefügt.")
        self.assertEqual(validated_prompt("Actual reply", attachment_reply=True), "Actual reply")

    def test_prompt_rejects_types_empty_controls_and_invalid_unicode(self):
        for value in [None, False, 3, [], {}, "", " \n\t ", "x" * 12001, "a\x00b", "a\x1bb", "a\x7fb", "a\x85b", "a\ud800b"]:
            with self.subTest(value=repr(value)[:40]), self.assertRaises(ValueError):
                validated_prompt(value)

    def test_request_key_requires_exact_lowercase_hex_identity(self):
        for value in ["0" * 32, "f" * 32, "0123456789abcdef" * 2]:
            with self.subTest(value=value):
                self.assertEqual(validated_request_key(value), value)
        for value in [None, 1, True, [], "", "a" * 31, "a" * 33, "A" * 32, "g" * 32, "a" * 32 + "\n"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validated_request_key(value)

    def test_reply_identifier_exact_integer_and_format_bounds(self):
        for value, expected in [(None, None), ("", None), ("1", 1), ("2147483646", 2147483646), ("2147483647", 2147483647)]:
            with self.subTest(value=value):
                self.assertEqual(reply_identifier(value), expected)
        for value in [True, 1, [], "0", "01", "-1", "1.0", "1e1", " 1", "1\n", "2147483648", "99999999999"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                reply_identifier(value)

    def test_digest_binds_prompt_order_metadata_and_does_not_mutate(self):
        entry = {"filename": "own.png", "content_type": "image/png", "sha256": "a" * 64, "extracted_text": None, "content": b"own"}
        uploads = [entry, {**entry, "filename": "other.png"}]
        original = deepcopy(uploads)
        digest = portal_digest("Own prompt", uploads)
        self.assertEqual(portal_digest("Own prompt", deepcopy(uploads)), digest)
        self.assertNotEqual(portal_digest("Other prompt", uploads), digest)
        self.assertNotEqual(portal_digest("Own prompt", list(reversed(uploads))), digest)
        for key, value in [("filename", "changed.png"), ("content_type", "image/jpeg"), ("sha256", "b" * 64), ("extracted_text", "changed")]:
            with self.subTest(key=key):
                self.assertNotEqual(portal_digest("Own prompt", [{**entry, key: value}, uploads[1]]), digest)
        self.assertEqual(uploads, original)
