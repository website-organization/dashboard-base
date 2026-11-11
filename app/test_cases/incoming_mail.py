import unittest
from email.message import EmailMessage

from app.mail_detail import MessageText, decoded_body
from app.mail_incoming_content import MailContentRejected, incoming_content


def own_message(body="Own text OwnCode001", subtype="plain", subject="own"):
    message = EmailMessage()
    message["From"] = "Own Sender <own@example.invalid>"
    message["Subject"] = subject
    message.set_content(body, subtype=subtype)
    return message


class IncomingMailCases(unittest.TestCase):
    def test_incoming_mail_prefers_plain_body_and_extracts_only_bounded_current_or_legacy_identifiers(self):
        message = own_message("OwnCode001 OwnCode001 Legacy01 XOwnCode001Y")
        message.add_alternative("<p>Foreign001</p>", subtype="html")
        sender, text, candidates = incoming_content(message.as_bytes())
        self.assertEqual(sender, "own@example.invalid")
        self.assertIn("OwnCode001 OwnCode001", text)
        self.assertNotIn("Foreign001", text)
        self.assertEqual(candidates, {"OwnCode001"})
        self.assertEqual(incoming_content(message.as_bytes(), legacy=True)[2], {"OwnCode001", "Legacy01"})

    def test_incoming_html_ignores_hidden_subtrees_and_keeps_permitted_links_without_active_content(self):
        message = own_message(
            "<head>Hidden0001</head><template><script>Hidden0002</script>Hidden0003</template>"
            '<style>Hidden0004</style><p>OwnCode001</p><a href="https://own.example.invalid/path">Own link</a>'
            '<a href="javascript:own()">Visible label</a><img src="cid:OwnImage01">',
            subtype="html",
        )
        _, text, candidates = incoming_content(message.as_bytes())
        self.assertTrue(all("Hidden000" + str(index) not in text for index in range(1, 5)))
        self.assertIn("https://own.example.invalid/path", text)
        self.assertIn("cid:OwnImage01", text)
        self.assertNotIn("javascript:", text)
        self.assertEqual(candidates, {"OwnCode001", "OwnImage01"})

    def test_incoming_automatic_bulk_list_and_report_messages_are_ignored_before_customer_matching(self):
        for field, value in [
            ("Auto-Submitted", "auto-replied"),
            ("Auto-Submitted", "yes"),
            ("Precedence", "bulk"),
            ("Precedence", "LIST"),
            ("Precedence", "junk"),
        ]:
            message = own_message()
            message[field] = value
            with self.subTest(field=field, value=value):
                self.assertIsNone(incoming_content(message.as_bytes()))
        message = own_message()
        message.set_type("multipart/report")
        self.assertIsNone(incoming_content(message.as_bytes()))

    def test_incoming_headers_sender_and_character_content_fail_closed(self):
        valid = own_message().as_bytes()
        for raw in [
            b"Subject:own\n\nOwnCode001",
            b"From:a@example.invalid,b@example.invalid\n\nOwnCode001",
            b"From:other@example.invalid\n" + valid,
            b"Subject:other\n" + valid,
            b"From:own@example.invalid\nSubject:own\nContent-Type:text/plain\n\nOwn\x00text",
        ]:
            with self.subTest(prefix=raw[:45]), self.assertRaises(MailContentRejected):
                incoming_content(raw)
        for length in [999, 1000, 1001]:
            with self.subTest(subject_length=length):
                if length > 1000:
                    with self.assertRaises(MailContentRejected):
                        incoming_content(own_message(subject="x" * length).as_bytes())
                else:
                    self.assertEqual(len(incoming_content(own_message(subject="x" * length).as_bytes())[1].split("\n", 1)[0]), length)

    def test_incoming_raw_and_combined_text_sizes_have_exact_independent_limits(self):
        message = own_message()
        message.make_mixed()
        raw = message.as_bytes()
        for size in [8 * 1024 * 1024 - 1, 8 * 1024 * 1024, 8 * 1024 * 1024 + 1]:
            content = raw + b" " * (size - len(raw))
            with self.subTest(raw_bytes=size):
                if size > 8 * 1024 * 1024:
                    with self.assertRaisesRegex(MailContentRejected, "MESSAGE_TOO_LARGE"):
                        incoming_content(content)
                else:
                    self.assertEqual(incoming_content(content)[2], {"OwnCode001"})
        header = b"From:own@example.invalid\nSubject:own\nContent-Type:text/plain; charset=utf-8\n\n"
        for size in [99999, 100000, 100001]:
            with self.subTest(text_size=size):
                if size > 100000:
                    with self.assertRaisesRegex(MailContentRejected, "INVALID_CONTENT"):
                        incoming_content(header + b"x" * (size - 5))
                else:
                    self.assertEqual(len(incoming_content(header + b"x" * (size - 5))[1]), size)

    def test_incoming_mime_part_count_includes_root_and_body_at_exact_limit(self):
        for count in [99, 100, 101]:
            message = own_message()
            for index in range(count - 2):
                message.add_attachment(b"Own attachment", maintype="application", subtype="octet-stream", filename=f"own-{index}.bin")
            self.assertEqual(sum(1 for _ in message.walk()), count)
            with self.subTest(parts=count):
                if count > 100:
                    with self.assertRaisesRegex(MailContentRejected, "TOO_MANY_PARTS"):
                        incoming_content(message.as_bytes())
                else:
                    self.assertEqual(incoming_content(message.as_bytes())[2], {"OwnCode001"})

    def test_incoming_unique_identifier_limit_is_exact_and_repetition_does_not_create_ambiguity(self):
        for count in [4095, 4096, 4097]:
            body = " ".join("X" + str(index).zfill(9) for index in range(count))
            with self.subTest(identifiers=count):
                if count > 4096:
                    with self.assertRaisesRegex(MailContentRejected, "TOO_MANY_IDENTIFIERS"):
                        incoming_content(own_message(body).as_bytes())
                else:
                    self.assertEqual(len(incoming_content(own_message(body).as_bytes())[2]), count)

    def test_stored_mail_body_decodes_declared_charset_and_recovers_unknown_or_broken_encoding(self):
        for charset, content, expected in [
            (None, b"Own text", "Own text"),
            ("iso-8859-1", b"Gr\xfc\xdfe", "Grüße"),
            ("unknown-charset", b"Own \xff", "Own �"),
            ("utf-8", "Eigene Grüße".encode(), "Eigene Grüße"),
        ]:
            part = EmailMessage()
            part.set_type("text/plain")
            if charset:
                part.set_param("charset", charset)
            part.set_payload(content)
            with self.subTest(charset=charset):
                self.assertEqual(decoded_body(part), expected)

    def test_stored_mail_html_preview_keeps_text_and_discards_script_and_style_content(self):
        parser = MessageText()
        parser.feed("<script>Own hidden script</script><style>Own hidden style</style><p>Own <b>visible</b></p><div>text</div>")
        parser.close()
        self.assertEqual(" ".join("".join(parser.fragments).split()), "Own visible text")
