import json
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app.job_report_files import report_file_sizes


class ReportSizeCacheCases(TestCase):
    def test_repeated_refresh_uses_previous_measurement_and_refreshes_after_thirty_seconds(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "manifest.json").write_text(json.dumps({"version": 1}))
            phase = root / "phase_1"
            phase.mkdir()
            (phase / "own-report.txt").write_bytes(b"first report")

            @contextmanager
            def manifest(*arguments, **keywords):
                yield root, {}

            with patch("app.job_report_files.artifact_manifest", manifest), patch("app.job_report_files.monotonic", return_value=100):
                first = report_file_sizes([1])
                self.assertEqual(first[1], (root / "manifest.json").stat().st_size + len(b"first report"))
                (phase / "second-report.txt").write_bytes(b"second report")
                with patch("app.job_report_files.subprocess.run", side_effect=AssertionError("Repeated directory scan")):
                    self.assertEqual(report_file_sizes([1]), first)
            with patch("app.job_report_files.artifact_manifest", manifest), patch("app.job_report_files.monotonic", return_value=131):
                self.assertEqual(report_file_sizes([1])[1], first[1] + len(b"second report"))
