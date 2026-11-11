import hashlib
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from werkzeug.datastructures import FileStorage

from app.portal_uploads import uploaded_files
from app.portal_video import verified_video, video_slot
from app.video_process import command
from integration.media_fixtures import video_file


class ActualVideoToolCases(unittest.TestCase):
    def test_actual_mp4_and_webm_probe_decode_and_upload_hash(self):
        with TemporaryDirectory() as location:
            for extension in ["mp4", "webm"]:
                with self.subTest(extension=extension):
                    content = video_file(Path(location), extension).read_bytes()
                    mime = "video/" + extension
                    entry = uploaded_files([FileStorage(stream=BytesIO(content), filename="own." + extension, content_type=mime)])[0]
                    self.assertEqual(entry["content_type"], mime)
                    self.assertEqual(entry["content"], content)
                    self.assertEqual(entry["sha256"], hashlib.sha256(content).hexdigest())
                    self.assertIsNone(entry["extracted_text"])

    def test_container_mismatch_truncation_and_audio_only_fail_closed(self):
        with TemporaryDirectory() as location:
            directory = Path(location)
            mp4 = video_file(directory, "mp4").read_bytes()
            audio = video_file(directory, "mp4", audio=True).read_bytes()
            for content, mime in [(mp4, "video/webm"), (mp4[:32], "video/mp4"), (audio, "video/mp4"), (b"garbage", "video/webm")]:
                with self.subTest(mime=mime, length=len(content)), self.assertRaises(ValueError):
                    verified_video(content, mime)
            self.assertEqual(verified_video(mp4, "video/mp4"), mp4)

    def test_actual_video_image_edge_boundary(self):
        with TemporaryDirectory() as location:
            directory = Path(location)
            for width in [4095, 4096, 4097]:
                with self.subTest(width=width):
                    content = video_file(directory, "mp4", size=f"{width}x16").read_bytes()
                    if width > 4096:
                        with self.assertRaises(ValueError):
                            verified_video(content, "video/mp4")
                    else:
                        self.assertEqual(verified_video(content, "video/mp4"), content)

    def test_actual_video_twenty_mebibyte_boundary(self):
        with TemporaryDirectory() as location:
            original = video_file(Path(location), "mp4").read_bytes()
            for difference in [-1, 0, 1]:
                with self.subTest(difference=difference):
                    content = original + b"\0" * (20 * 1024 * 1024 + difference - len(original))
                    file = FileStorage(stream=BytesIO(content), filename="own.mp4", content_type="video/mp4")
                    if difference > 0:
                        with self.assertRaisesRegex(ValueError, "20 MB"):
                            uploaded_files([file])
                    else:
                        self.assertEqual(uploaded_files([file])[0]["content"], content)

    def test_video_slot_and_subprocess_protocol_boundary(self):
        self.assertTrue(video_slot.acquire(timeout=1))
        try:
            with self.assertRaisesRegex(ValueError, "gerade"):
                verified_video(b"not decoded while busy", "video/mp4")
        finally:
            video_slot.release()
        with self.assertRaises(ValueError):
            verified_video(b"not supported", "video/ogg")
        for operation in ["probe", "decode"]:
            with self.subTest(operation=operation):
                arguments = command(operation, "own local path.mp4")
                self.assertEqual(arguments[arguments.index("-protocol_whitelist") + 1], "file")
                self.assertIn("own local path.mp4", arguments)
        with self.assertRaises(ValueError):
            command("unknown", "own.mp4")
