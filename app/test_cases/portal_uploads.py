import hashlib
import struct
import unittest
import zlib
from io import BytesIO

from PIL import Image
from werkzeug.datastructures import FileStorage

from app.portal_uploads import uploaded_files


def image_bytes(format="PNG", size=None):
    stream = BytesIO()
    Image.new("RGB", (2, 2), "blue").save(stream, format=format)
    content = stream.getvalue()
    return content if size is None else content + b"\0" * (size - len(content))


def storage(content, name="own.png", mime="image/png"):
    return FileStorage(stream=BytesIO(content), filename=name, content_type=mime)


class PortalUploadCases(unittest.TestCase):
    def test_bomb_dimensions_and_truncated_pixel_payload_fail_closed(self):
        for width, height in [(20000, 20000), (6000, 7000), (10, 10)]:
            with self.subTest(width=width, height=height):
                content = bytearray(image_bytes())
                content[16:24] = struct.pack(">II", width, height)
                content[29:33] = struct.pack(">I", zlib.crc32(content[12:29]))
                with self.assertRaises(ValueError):
                    uploaded_files([storage(bytes(content))])

    def test_actual_image_content_overrides_untrusted_mime(self):
        for format, mime in [("PNG", "image/png"), ("JPEG", "image/jpeg"), ("WEBP", "image/webp"), ("GIF", "image/gif")]:
            with self.subTest(format=format):
                content = image_bytes(format)
                entries = uploaded_files([storage(content, mime="application/octet-stream")])
                self.assertEqual(len(entries), 1)
                self.assertEqual(entries[0]["content_type"], mime)
                self.assertEqual(entries[0]["content"], content)
                self.assertEqual(entries[0]["sha256"], hashlib.sha256(content).hexdigest())
                self.assertIsNone(entries[0]["extracted_text"])

    def test_file_count_and_empty_upload_are_distinct(self):
        for count in [0, 7, 8, 9]:
            with self.subTest(count=count):
                files = [storage(image_bytes()) for _ in range(count)]
                if count == 9:
                    with self.assertRaisesRegex(ValueError, "acht"):
                        uploaded_files(files)
                else:
                    self.assertEqual(len(uploaded_files(files)), count)
        self.assertEqual(uploaded_files([storage(b"", name="")]), [])
        with self.assertRaisesRegex(ValueError, "6 MB"):
            uploaded_files([storage(b"")])

    def test_real_image_size_at_and_around_six_mebibytes(self):
        limit = 6 * 1024 * 1024
        for difference in [-1, 0, 1]:
            with self.subTest(difference=difference):
                content = image_bytes(size=limit + difference)
                if difference == 1:
                    with self.assertRaisesRegex(ValueError, "6 MB"):
                        uploaded_files([storage(content)])
                else:
                    self.assertEqual(len(uploaded_files([storage(content)])[0]["content"]), limit + difference)

    def test_total_upload_size_at_and_around_thirty_two_mebibytes(self):
        unit = 1024 * 1024
        for difference in [-1, 0, 1]:
            with self.subTest(difference=difference):
                files = [storage(image_bytes(size=6 * unit)) for _ in range(5)]
                files.append(storage(image_bytes(size=2 * unit + difference)))
                if difference == 1:
                    with self.assertRaisesRegex(ValueError, "32 MB"):
                        uploaded_files(files)
                else:
                    entries = uploaded_files(files)
                    self.assertEqual(sum(len(entry["content"]) for entry in entries), 32 * unit + difference)

    def test_invalid_or_unsupported_image_does_not_pass_by_extension(self):
        for content, mime in [
            (b"own text", "image/png"),
            (b"\x89PNG\r\n\x1a\ninvalid", "image/png"),
            (b'<svg xmlns="http://www.w3.org/2000/svg"></svg>', "image/svg+xml"),
            (image_bytes("BMP"), "image/bmp"),
            (b"OggS" + b"x" * 30, "video/ogg"),
        ]:
            with self.subTest(mime=mime), self.assertRaises(ValueError):
                uploaded_files([storage(content, name="misleading.png", mime=mime)])

    def test_filename_is_local_bounded_and_hash_binds_exact_bytes(self):
        content = image_bytes()
        for name, expected in [
            ("../../own.png", "own.png"),
            ("C:\\private\\own.png", "own.png"),
            ("own\x00\n\r\t\x7f.png", "own.png"),
            ("a" * 151, "a" * 150),
            ("\x00\n", "Datei"),
            ("Grüße.png", "Grüße.png"),
        ]:
            with self.subTest(name=repr(name)):
                entry = uploaded_files([storage(content, name=name)])[0]
                self.assertEqual(entry["filename"], expected)
                self.assertEqual(entry["sha256"], hashlib.sha256(entry["content"]).hexdigest())
