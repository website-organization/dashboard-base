import unittest

from app.mail_errors import MailContextUnavailable
from app.mail_message import email_address, mail_fingerprint, outbox_marker
from app.test_cases.mail_fixtures import own_message, wire


class MailMessageCases(unittest.TestCase):
    def test_mail_addresses_require_single_ascii_recipient_and_exact_length(self):
        self.assertEqual(email_address("  Own@example.org  "), "Own@example.org")
        for size in [253, 254, 255]:
            value = "a" * 64 + "@" + "b" * 63 + "." + "c" * 63 + "." + "d" * (size - 193)
            with self.subTest(size=size):
                if size > 254:
                    with self.assertRaises(MailContextUnavailable):
                        email_address(value)
                else:
                    self.assertEqual(email_address(value), value)
        for value in [
            None,
            [],
            True,
            "",
            "a",
            "a@",
            "@example.org",
            "a@example.org,b@example.org",
            "Name <a@example.org>",
            "ä@example.org",
            "a@exämple.org",
            "own\r\nBcc: other@example.org",
            "own\x00@example.org",
            "own\x7f@example.org",
        ]:
            with self.subTest(value=value), self.assertRaises(MailContextUnavailable):
                email_address(value)

    def test_actual_mime_keeps_plain_html_escaped_and_exact_pdf_attachment(self):
        message = own_message()
        self.assertEqual(str(message["To"]), "own-recipient@example.invalid")
        self.assertEqual(str(message["Subject"]), "Own subject äöü <safe>")
        self.assertIn('<script>alert("own")</script>', message.get_body(preferencelist=("plain",)).get_content())
        html = message.get_body(preferencelist=("html",)).get_content()
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn('href="https://example.org/own?x=1&amp;y=2"', html)
        attachment = list(message.iter_attachments())
        self.assertEqual(len(attachment), 1)
        self.assertEqual((attachment[0].get_filename(), attachment[0].get_content_type()), ("own.pdf", "application/pdf"))
        self.assertEqual(attachment[0].get_payload(decode=True), b"own exact PDF bytes")
        self.assertEqual(outbox_marker(wire(message)), "<own-message@example.invalid>")

    def test_fingerprint_ignores_transport_date_boundary_and_rewritten_message_id_with_marker(self):
        original = own_message()
        digest = mail_fingerprint(wire(original))
        changed = own_message()
        changed.replace_header("Date", "Fri, 2 Jan 2026 12:00:00 +0000")
        changed.replace_header("Message-ID", "<provider-rewritten@example.invalid>")
        self.assertEqual(mail_fingerprint(wire(changed)), digest)
        legacy = own_message()
        del legacy["X-Website-Outbox-ID"]
        before = mail_fingerprint(wire(legacy))
        legacy.replace_header("Message-ID", "<different-legacy@example.invalid>")
        self.assertNotEqual(mail_fingerprint(wire(legacy)), before)

    def test_fingerprint_binds_identity_bodies_and_attachment_bytes_and_name(self):
        digest = mail_fingerprint(wire(own_message()))
        for name, value in [
            ("From", "other@example.invalid"),
            ("To", "other@example.invalid"),
            ("Reply-To", "other@example.invalid"),
            ("Subject", "Own changed subject"),
            ("X-Website-Outbox-ID", "<other-marker@example.invalid>"),
        ]:
            with self.subTest(header=name):
                changed = own_message()
                changed.replace_header(name, value)
                self.assertNotEqual(mail_fingerprint(wire(changed)), digest)
        for kind in ["plain", "html"]:
            with self.subTest(body=kind):
                changed = own_message()
                changed.get_body(preferencelist=(kind,)).set_content("Own changed body", subtype=kind)
                self.assertNotEqual(mail_fingerprint(wire(changed)), digest)
        for change in ["filename", "bytes"]:
            with self.subTest(attachment=change):
                changed = own_message()
                attachment = list(changed.iter_attachments())[0]
                if change == "filename":
                    attachment.set_param("filename", "changed.pdf", header="Content-Disposition")
                else:
                    attachment.set_content(b"own changed bytes", maintype="application", subtype="pdf", disposition="attachment", filename="own.pdf")
                self.assertNotEqual(mail_fingerprint(wire(changed)), digest)

    def test_duplicate_missing_and_extra_recipient_headers_are_rejected(self):
        content = wire(own_message())
        for name in ["From", "To", "Reply-To", "Subject", "Message-ID", "X-Website-Outbox-ID", "Cc", "Bcc", "Resent-To"]:
            with self.subTest(duplicate_or_extra=name), self.assertRaises(MailContextUnavailable):
                mail_fingerprint((name + ": own@example.invalid\r\n").encode() + content)
        for name in ["From", "To", "Reply-To", "Subject", "Message-ID"]:
            changed = own_message()
            del changed[name]
            with self.subTest(missing=name), self.assertRaises(MailContextUnavailable):
                mail_fingerprint(wire(changed))

    def test_outbox_marker_exact_format_size_and_missing_marker(self):
        self.assertIsNone(outbox_marker(b"Subject: own\r\n\r\nOwn body"))
        for size in [179, 180, 181]:
            value = "<" + "a" * (size - len("<@example.org>")) + "@example.org>"
            self.assertEqual(len(value), size)
            content = ("X-Website-Outbox-ID: " + value + "\r\n\r\nOwn body").encode()
            with self.subTest(size=size):
                if size > 180:
                    with self.assertRaises(MailContextUnavailable):
                        outbox_marker(content)
                else:
                    self.assertEqual(outbox_marker(content), value)
        for value in ["", "own@example.org", "<own value@example.org>", "<own@bad_domain>"]:
            with self.subTest(value=value), self.assertRaises(MailContextUnavailable):
                outbox_marker(("X-Website-Outbox-ID: " + value + "\r\n\r\n").encode())
