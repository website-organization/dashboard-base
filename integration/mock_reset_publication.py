from contextlib import nullcontext
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.mock_run_reset import reset_case


class MockResetPublicationCases(TestCase):
    def test_source_cleanup_continues_to_preview_without_github_wait(self):
        case = SimpleNamespace(id=1, stage="RESET_FILES", slug="target-mock-site-01", report={})
        source = {"commit": "a" * 40, "build_commits": ["b" * 40]}
        with (
            patch("app.mock_run_reset.remove_mock_source", return_value=source),
            patch("app.mock_run_reset.reset_guard", return_value=nullcontext((case, None, None))),
        ):
            reset_case(case)
        self.assertEqual(case.stage, "RESET_PREVIEW")
        self.assertEqual(case.report["reset_source"], source)

    def test_existing_ci_wait_continues_without_requesting_removed_workflow(self):
        case = SimpleNamespace(id=1, stage="RESET_CI", report={})
        with patch("app.mock_run_reset.reset_guard", return_value=nullcontext((case, None, None))):
            reset_case(case)
        self.assertEqual(case.stage, "RESET_PREVIEW")
