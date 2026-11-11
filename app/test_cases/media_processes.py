import subprocess
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app.media_formats import formats, verified_media
from app.portal_documents import document_process
from app.portal_uploads import pdf_text
from app.portal_video import verified_video, video_operation, video_slot


class MediaProcessCases(unittest.TestCase):
    def test_supported_website_image_formats_still_decode(self):
        for format, (extension, mime) in formats.items():
            with self.subTest(format=format):
                output = BytesIO()
                Image.new("RGB", (32, 32), "blue").save(output, format=format)
                content = output.getvalue()
                self.assertEqual(verified_media("application/octet-stream", content), (extension, mime, content))

    def test_pdf_failure_timeout_and_output_limits_remove_private_files(self):
        for mode in ["os-error", "timeout", "nonzero", "missing", "oversized", "valid"]:
            paths = []

            def boundary(command, mode=mode, paths=paths, **arguments):
                source, destination = Path(command[-2]), Path(command[-1])
                paths.extend([source, destination])
                self.assertEqual(source.stat().st_mode & 0o077, 0)
                self.assertEqual(source.read_bytes(), b"own isolated PDF")
                self.assertEqual((arguments["timeout"], arguments["umask"], arguments["stdin"]), (15, 0o077, subprocess.DEVNULL))
                if mode == "os-error":
                    raise OSError("Own boundary unavailable")
                if mode == "timeout":
                    raise subprocess.TimeoutExpired(command, 15)
                if mode in {"valid", "oversized"}:
                    destination.write_bytes(b"Own PDF text" if mode == "valid" else b"x" * 131073)
                return SimpleNamespace(returncode=1 if mode == "nonzero" else 0)

            with self.subTest(mode=mode), patch("app.portal_uploads.subprocess.run", side_effect=boundary):
                if mode == "valid":
                    self.assertEqual(pdf_text(b"own isolated PDF"), "Own PDF text")
                else:
                    with self.assertRaises(ValueError):
                        pdf_text(b"own isolated PDF")
            self.assertTrue(paths)
            self.assertTrue(all(not path.exists() for path in paths))

    def test_video_process_failure_timeout_and_bounded_output(self):
        for mode in ["os-error", "timeout", "nonzero", "oversized", "valid"]:
            outputs = []

            def boundary(command, mode=mode, outputs=outputs, **arguments):
                output = arguments["stdout"]
                outputs.append(output)
                self.assertEqual((arguments["timeout"], arguments["umask"]), (12, 0o077))
                self.assertEqual(arguments["stdin"], subprocess.DEVNULL)
                if mode == "os-error":
                    raise OSError("Own boundary unavailable")
                if mode == "timeout":
                    raise subprocess.TimeoutExpired(command, 12)
                output.write(b"x" * 65537 if mode == "oversized" else b"own probe output")
                return SimpleNamespace(returncode=1 if mode == "nonzero" else 0)

            with self.subTest(mode=mode), patch("app.portal_video.subprocess.run", side_effect=boundary):
                if mode == "valid":
                    self.assertEqual(video_operation("probe", Path("own.mp4")), b"own probe output")
                else:
                    with self.assertRaises(ValueError):
                        video_operation("probe", Path("own.mp4"))
            self.assertTrue(outputs)
            self.assertTrue(all(output.closed for output in outputs))

    def test_document_process_errors_and_output_limits_close_transport(self):
        for mode in ["os-error", "timeout", "nonzero", "oversized", "valid"]:
            outputs = []

            def boundary(command, mode=mode, outputs=outputs, **arguments):
                output = arguments["stdout"]
                outputs.append(output)
                self.assertEqual((arguments["timeout"], arguments["umask"]), (25, 0o077))
                self.assertEqual(arguments["stdin"], subprocess.DEVNULL)
                if mode == "os-error":
                    raise OSError("Own boundary unavailable")
                if mode == "timeout":
                    raise subprocess.TimeoutExpired(command, 25)
                output.write(b"x" * 65537 if mode == "oversized" else b"Own document output")
                return SimpleNamespace(returncode=1 if mode == "nonzero" else 0)

            with self.subTest(mode=mode), patch("app.portal_documents.subprocess.run", side_effect=boundary):
                if mode == "valid":
                    self.assertEqual(document_process("info", Path("own.pdf")), "Own document output")
                else:
                    with self.assertRaises(ValueError):
                        document_process("info", Path("own.pdf"))
            self.assertTrue(outputs)
            self.assertTrue(all(output.closed for output in outputs))

    def test_video_decoder_slot_is_released_after_transport_failure(self):
        with patch("app.portal_video.subprocess.run", side_effect=OSError("Own unavailable decoder")), self.assertRaises(ValueError):
            verified_video(b"own isolated bytes", "video/mp4")
        self.assertTrue(video_slot.acquire(blocking=False))
        video_slot.release()
