import hashlib
import json
import runpy
import subprocess
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas

from app.media_formats import verified_media


def original_pdf(pages=1, encrypted=False):
    output = BytesIO()
    canvas = Canvas(output, encrypt=StandardEncryption("own-password") if encrypted else None, invariant=1)
    for _ in range(pages):
        canvas.drawString(20, 20, "Own original product documentation")
        canvas.showPage()
    canvas.save()
    return output.getvalue()


class MediaPdfCases(unittest.TestCase):
    def test_original_pdf_uses_actual_parser_preserves_all_bytes_and_has_no_upload_page_limit(self):
        content = original_pdf(pages=21)
        self.assertEqual(verified_media("application/save; Charset=UTF-8", content), (".pdf", "application/pdf", content))

    def test_invalid_encrypted_or_unreadable_original_pdf_is_rejected(self):
        for content in [b"%PDF-invalid", original_pdf(encrypted=True), b"%PDF-1.7\n<html>not a PDF</html>"]:
            with self.subTest(size=len(content)), self.assertRaises(ValueError):
                verified_media("application/pdf", content)
        with patch("app.media_pdf.subprocess.run", side_effect=subprocess.TimeoutExpired("pdfinfo", 15)), self.assertRaises(ValueError):
            verified_media("application/pdf", original_pdf())

    def test_download_child_emits_original_pdf_bytes_and_exact_source_hash_despite_wrong_mime(self):
        from app import media_process

        url, content = "https://own.example.invalid/product.pdf", original_pdf()
        incoming = SimpleNamespace(buffer=BytesIO(json.dumps({"url": url}).encode()))
        outgoing = SimpleNamespace(buffer=BytesIO())
        with (
            patch("app.source_http.fetch_public", return_value=(url, "application/save", content)),
            patch("sys.stdin", incoming),
            patch("sys.stdout", outgoing),
        ):
            runpy.run_path(media_process.__file__, run_name="__main__")
        header, binary = outgoing.buffer.getvalue().split(b"\n", 1)
        metadata = json.loads(header)
        self.assertEqual(binary, content)
        self.assertEqual((metadata["extension"], metadata["content_type"]), (".pdf", "application/pdf"))
        self.assertEqual(metadata["source_sha256"], hashlib.sha256(content).hexdigest())
        self.assertEqual(metadata["sha256"], metadata["source_sha256"])
