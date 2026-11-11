import hashlib
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from werkzeug.datastructures import FileStorage

from app.portal_documents import document_images, document_page_count, validate_document_pages
from app.portal_uploads import pdf_text, uploaded_files
from integration.media_fixtures import pdf_bytes


class ActualDocumentToolCases(unittest.TestCase):
    def test_real_pdf_text_content_detection_and_exact_hash(self):
        content = pdf_bytes(text="Own PDF text")
        entries = uploaded_files([FileStorage(stream=BytesIO(content), filename="own-image.png", content_type="image/png")])
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["content_type"], "application/pdf")
        self.assertEqual(entry["content"], content)
        self.assertEqual(entry["sha256"], hashlib.sha256(content).hexdigest())
        self.assertIn("Own PDF text", entry["extracted_text"])
        validate_document_pages(entries)

    def test_real_pdf_page_boundary_and_combined_limit(self):
        with TemporaryDirectory() as location:
            path = Path(location) / "own.pdf"
            for pages in [1, 19, 20, 21]:
                with self.subTest(pages=pages):
                    path.write_bytes(pdf_bytes(pages=pages))
                    if pages > 20:
                        with self.assertRaisesRegex(ValueError, "20"):
                            document_page_count(path)
                    else:
                        self.assertEqual(document_page_count(path), pages)
        for pages, allowed in [([10, 9], True), ([10, 10], True), ([10, 11], False)]:
            with self.subTest(combined=pages):
                uploads = [{"content_type": "application/pdf", "content": pdf_bytes(pages=count)} for count in pages]
                if allowed:
                    self.assertIsNone(validate_document_pages(uploads))
                else:
                    with self.assertRaisesRegex(ValueError, "20"):
                        validate_document_pages(uploads)

    def test_real_encrypted_and_malformed_pdf_fail_closed(self):
        for content in [b"%PDF-invalid", pdf_bytes(encrypted=True), b"not a pdf"]:
            with self.subTest(prefix=content[:12]):
                with self.assertRaises(ValueError):
                    pdf_text(content)
                with TemporaryDirectory() as location:
                    path = Path(location) / "own.pdf"
                    path.write_bytes(content)
                    with self.assertRaises(ValueError):
                        document_page_count(path)

    def test_scan_and_text_pages_render_in_order_with_private_permissions(self):
        for scan in [False, True]:
            with self.subTest(scan=scan), TemporaryDirectory() as location:
                directory = Path(location)
                source = directory / "own.pdf"
                source.write_bytes(pdf_bytes(pages=2, scan=scan))
                if scan:
                    self.assertEqual(pdf_text(source.read_bytes()).strip(), "")
                pages = document_images(source, directory, remaining=2)
                self.assertEqual([page.name for page in pages], ["page-1.jpg", "page-2.jpg"])
                self.assertEqual(len(pages), 2)
                for page in pages:
                    self.assertEqual(page.stat().st_mode & 0o077, 0)
                    with Image.open(page) as image:
                        self.assertEqual(image.format, "JPEG")
                        self.assertLessEqual(max(image.size), 1600)
                        if scan:
                            red, _green, blue = image.convert("RGB").getpixel((image.width // 2, image.height // 2))
                            self.assertGreater(blue, red + 100)
                with self.assertRaisesRegex(ValueError, "20"):
                    document_images(source, directory, remaining=1)

    def test_real_pdf_text_excerpt_is_bounded_and_marked(self):
        text = "Own readable line " * 2
        content = pdf_bytes(pages=20, text=text, lines=50)
        extracted = pdf_text(content)
        self.assertGreater(len(extracted), 0)
        marker = "\n[Textauszug gekürzt; vollständige Seitenbilder sind beigefügt.]"
        self.assertEqual(len(extracted), 32000 + len(marker))
        self.assertTrue(extracted.endswith(marker))
        self.assertIn("Own readable line", extracted)
