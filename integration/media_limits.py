import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class ActualMediaResourceLimitCases(unittest.TestCase):
    def test_actual_child_kernel_limits_survive_tool_exec(self):
        cases = [
            ("app.video_process", "ffprobe", ["probe", "own.mp4"], 8, 65536),
            ("app.portal_uploads", "pdftotext", ["own.pdf", "own.txt"], 8, 131072),
            ("app.document_process", "pdfinfo", ["info", "own.pdf"], 12, 4 * 1024 * 1024),
        ]
        with TemporaryDirectory() as location:
            directory = Path(location)
            for module, binary, arguments, seconds, output_bytes in cases:
                with self.subTest(module=module):
                    source = directory / (binary + ".fifo")
                    os.mkfifo(source, mode=0o600)
                    arguments = [
                        str(source) if value in {"own.mp4", "own.pdf"} else str(directory / value) if value == "own.txt" else value
                        for value in arguments
                    ]
                    with subprocess.Popen(
                        [sys.executable, "-m", module, *arguments],
                        env={"PATH": os.defpath, "LANG": "C.UTF-8"},
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                    ) as process:
                        try:
                            deadline = time.monotonic() + 10
                            command = Path(f"/proc/{process.pid}/comm")
                            while process.poll() is None and time.monotonic() < deadline:
                                if command.read_text().strip() == binary:
                                    break
                                time.sleep(0.01)
                            self.assertIsNone(process.poll(), "Own tool exited before its blocked input was inspected")
                            self.assertEqual(command.read_text().strip(), binary)
                            limits = Path(f"/proc/{process.pid}/limits").read_text()
                            for label, expected in [
                                ("Max address space", 512 * 1024 * 1024),
                                ("Max cpu time", seconds),
                                ("Max file size", output_bytes),
                            ]:
                                actual = re.search(r"^" + label + r"\s+(\d+)\s+(\d+)\s", limits, re.MULTILINE)
                                self.assertIsNotNone(actual, label)
                                self.assertEqual([int(actual[1]), int(actual[2])], [expected, expected])
                        finally:
                            process.terminate()
                            try:
                                process.communicate(timeout=2)
                            except subprocess.TimeoutExpired:
                                process.kill()
                                process.communicate(timeout=2)
