import json
import os
from unittest.mock import patch

from app.admin_lead_progress import lead_report_progress
from app.test_cases.lead_progress_fixture import LeadProgressFixture


class LeadProgressFileCases(LeadProgressFixture):
    def test_live_progress_requires_owned_task_and_protected_actual_response_directory(self):
        for state in [None, [], "foreign", {}, {"task_id": None}, {"task_id": "../foreign"}, {"task_id": True}]:
            with self.subTest(state=state):
                self.job.payload["state"] = state
                self.assertIs(lead_report_progress(self.job, self.report), self.report)
        self.job.payload["state"] = self.state
        self.publish(self.progress())
        link = self.directory / "own-root-link"
        link.symlink_to(self.directory, target_is_directory=True)
        for root in [link, self.directory / "missing", self.path]:
            with self.subTest(root=root.name):
                self.application.config["MOCK_BROWSER_RESPONSES"] = str(root)
                self.assertIs(lead_report_progress(self.job, self.report), self.report)
        self.application.config["MOCK_BROWSER_RESPONSES"] = str(self.directory)
        self.directory.chmod(0o707)
        self.assertIs(lead_report_progress(self.job, self.report), self.report)
        self.directory.chmod(0o700)

    def test_live_progress_actual_read_has_exact_byte_limit_and_rejects_growth_after_metadata(self):
        content = json.dumps(self.progress()).encode()
        for size in [8191, 8192, 8193]:
            with self.subTest(bytes=size):
                self.path.write_bytes(content + b" " * (size - len(content)))
                self.path.chmod(0o640)
                result = lead_report_progress(self.job, self.report)
                if size > 8192:
                    self.assertIs(result, self.report)
                else:
                    self.assertEqual([check["status"] for check in result["checks"]], ["PASSED", "PASSED", "RUNNING", *["SKIPPED"] * 3])
        self.publish(self.progress())
        actual_fstat = os.fstat

        def grow_after_metadata(descriptor):
            metadata = actual_fstat(descriptor)
            self.path.write_bytes(b"x" * 8193)
            return metadata

        with self.subTest(case="actual-file-growth-after-metadata"):
            with patch("app.admin_lead_progress.os.fstat", side_effect=grow_after_metadata):
                self.assertIs(lead_report_progress(self.job, self.report), self.report)
            self.assertEqual(self.path.stat().st_size, 8193)
