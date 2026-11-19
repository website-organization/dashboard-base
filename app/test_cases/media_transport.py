import hashlib
import json
import signal
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.media_process import MediaUnavailable, collect_public_media


class MediaTransportCases(unittest.TestCase):
    def test_download_filename_is_opt_in_and_validated_with_the_unchanged_binary_transport(self):
        metadata = {**self.metadata, "filename": "Original file.png"}
        self.process.communicate.return_value = (self.frame(metadata), None)
        self.assertEqual(collect_public_media(self.metadata["final_url"], response_filename=True), (metadata, self.content))
        self.assertEqual(json.loads(self.process.communicate.call_args.args[0]), {"url": self.metadata["final_url"], "response_filename": True})
        with self.assertRaises(MediaUnavailable):
            collect_public_media(self.metadata["final_url"])
        for name in [1, [], "../foreign.pdf", "", "x" * 241]:
            self.process.communicate.return_value = (self.frame({**metadata, "filename": name}), None)
            with self.subTest(name=name), self.assertRaises(MediaUnavailable):
                collect_public_media(self.metadata["final_url"], response_filename=True)

    def setUp(self):
        self.content = b"Own opaque media response"
        self.metadata = {
            "extension": ".png",
            "content_type": "image/png",
            "source_sha256": "a" * 64,
            "sha256": hashlib.sha256(self.content).hexdigest(),
            "final_url": "https://own.example.invalid/own.png",
        }
        self.process = SimpleNamespace(pid=999999, returncode=0, communicate=Mock(), wait=Mock())
        self.process.communicate.return_value = (self.frame(), None)
        boundary = patch("app.media_process.subprocess.Popen", return_value=self.process)
        self.launch = boundary.start()
        self.addCleanup(boundary.stop)
        boundary = patch("app.media_process.os.killpg")
        self.kill = boundary.start()
        self.addCleanup(boundary.stop)

    def frame(self, metadata=None, content=None):
        return json.dumps(self.metadata if metadata is None else metadata).encode() + b"\n" + (self.content if content is None else content)

    def test_media_process_preserves_verified_frame_hash_and_uses_private_bounded_child_transport(self):
        self.assertEqual(collect_public_media(self.metadata["final_url"]), (self.metadata, self.content))
        command = self.launch.call_args.args[0]
        options = self.launch.call_args.kwargs
        self.assertEqual(command[1:], ["-m", "app.media_process"])
        self.assertTrue(options["start_new_session"])
        self.assertEqual((options["stdin"], options["stdout"], options["stderr"]), (subprocess.PIPE, subprocess.PIPE, subprocess.DEVNULL))
        body = json.loads(self.process.communicate.call_args.args[0])
        self.assertEqual(body, {"url": self.metadata["final_url"]})
        self.assertEqual(self.process.communicate.call_args.kwargs["timeout"], 35)
        self.assertLessEqual(set(options["env"]), {"PATH", "LANG", "SSL_CERT_FILE", "SSL_CERT_DIR"})
        self.kill.assert_not_called()

    def test_media_process_malformed_metadata_types_never_escape_as_unhandled_protocol_errors(self):
        for field, value in [
            ("extension", []),
            ("extension", {}),
            ("extension", None),
            ("extension", ".exe"),
            ("content_type", None),
            ("content_type", "x" * 81),
            ("source_sha256", []),
            ("source_sha256", "z" * 64),
            ("sha256", "f" * 64),
            ("final_url", None),
            ("final_url", "x" * 4097),
        ]:
            self.process.communicate.return_value = (self.frame({**self.metadata, field: value}), None)
            with self.subTest(field=field, value=value), self.assertRaises(MediaUnavailable):
                collect_public_media(self.metadata["final_url"])
        for metadata in [[], True, {**self.metadata, "extra": True}, {key: value for key, value in self.metadata.items() if key != "sha256"}]:
            self.process.communicate.return_value = (self.frame(metadata), None)
            with self.subTest(metadata=metadata), self.assertRaises(MediaUnavailable):
                collect_public_media(self.metadata["final_url"])

    def test_media_process_frame_header_binary_size_and_input_deadline_are_bounded(self):
        header = json.dumps(self.metadata).encode()
        for size in [16383, 16384, 16385]:
            self.process.communicate.return_value = (header + b" " * (size - len(header)) + b"\n" + self.content, None)
            with self.subTest(header=size):
                if size > 16384:
                    with self.assertRaises(MediaUnavailable):
                        collect_public_media(self.metadata["final_url"])
                else:
                    self.assertEqual(collect_public_media(self.metadata["final_url"])[1], self.content)
        for size in [0, 20 * 1024 * 1024 - 1, 20 * 1024 * 1024, 20 * 1024 * 1024 + 1]:
            content = b"x" * size
            metadata = {**self.metadata, "sha256": hashlib.sha256(content).hexdigest()}
            self.process.communicate.return_value = (self.frame(metadata, content), None)
            with self.subTest(bytes=size):
                if size == 0 or size > 20 * 1024 * 1024:
                    with self.assertRaises(MediaUnavailable):
                        collect_public_media(self.metadata["final_url"])
                else:
                    self.assertEqual(collect_public_media(self.metadata["final_url"])[1], content)
        self.process.communicate.return_value = (self.frame(), None)
        for timeout in [False, 0, -1, 59.999, 60, 60.001, float("nan")]:
            with self.subTest(timeout=timeout):
                if type(timeout) is bool or not 0 < timeout <= 60:
                    with self.assertRaises(MediaUnavailable):
                        collect_public_media(self.metadata["final_url"], timeout)
                else:
                    self.assertEqual(collect_public_media(self.metadata["final_url"], timeout)[1], self.content)
        self.process.returncode = 1
        with self.assertRaises(MediaUnavailable):
            collect_public_media(self.metadata["final_url"])
        self.process.returncode = 0
        for output in [b"", b"not-json\nOwn bytes", b"\xff\nOwn bytes", b"no separator"]:
            self.process.communicate.return_value = (output, None)
            with self.subTest(output=output), self.assertRaises(MediaUnavailable):
                collect_public_media(self.metadata["final_url"])

    def test_media_process_timeout_or_interrupt_kills_only_own_process_group_and_waits(self):
        for error, expected in [
            (subprocess.TimeoutExpired("own child", 35), MediaUnavailable),
            (KeyboardInterrupt(), KeyboardInterrupt),
            (OSError(), OSError),
        ]:
            self.process.communicate.side_effect = error
            self.kill.reset_mock()
            self.process.wait.reset_mock()
            with self.subTest(error=type(error).__name__), self.assertRaises(expected):
                collect_public_media(self.metadata["final_url"])
            self.kill.assert_called_once_with(self.process.pid, signal.SIGKILL)
            self.process.wait.assert_called_once_with(timeout=5)
