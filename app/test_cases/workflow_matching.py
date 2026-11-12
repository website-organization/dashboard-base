import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from app.github_workflow import WorkflowUnavailable, matching_retirement_run


class WorkflowMatchingCases(unittest.TestCase):
    def payload(self):
        return {"operation": "a" * 32, "state": {"dispatch_started_at": "2026-11-12T03:00:00.123456+00:00", "failed_runs": [12]}}

    def test_workflow_matching_paginates_fixed_scope_and_ignores_foreign_failed_and_noninteger_ids(self):
        own = "Retire demo " + "a" * 32
        first = [{"id": index + 100, "display_title": "foreign"} for index in range(100)]
        second = [{"id": value, "display_title": own} for value in [True, False, 0, -1, "999", 13.0, 11, 12, 14]]
        with patch("app.github_workflow.workflow_request", side_effect=[{"workflow_runs": first}, {"workflow_runs": second}]) as request:
            self.assertEqual(matching_retirement_run(self.payload()), 14)
        self.assertEqual(request.call_count, 2)
        for page, call in enumerate(request.call_args_list, 1):
            method, path = call.args
            self.assertEqual(
                (method, urlsplit(path).path), ("GET", "/repos/website-organization/bievjucs-websites/actions/workflows/retire-demo.yml/runs")
            )
            self.assertEqual(
                parse_qs(urlsplit(path).query),
                {
                    "event": ["workflow_dispatch"],
                    "branch": ["main"],
                    "per_page": ["100"],
                    "page": [str(page)],
                    "created": [">=2026-11-12T03:00:00+00:00"],
                },
            )

    def test_workflow_matching_empty_short_and_ten_full_pages_are_distinct_bounded_outcomes(self):
        full = {"workflow_runs": [{"id": index + 1, "display_title": "foreign"} for index in range(100)]}
        for pages, expected in [([{"workflow_runs": []}], 1), ([full, {"workflow_runs": []}], 2)]:
            with self.subTest(pages=expected), patch("app.github_workflow.workflow_request", side_effect=pages) as request:
                self.assertIsNone(matching_retirement_run(self.payload()))
                self.assertEqual(request.call_count, expected)
        with patch("app.github_workflow.workflow_request", return_value=full) as request, self.assertRaises(WorkflowUnavailable):
            matching_retirement_run(self.payload())
        self.assertEqual(request.call_count, 10)

    def test_workflow_matching_malformed_provider_pages_never_become_empty_search_success(self):
        invalid = [
            None,
            [],
            {},
            {"workflow_runs": None},
            {"workflow_runs": {}},
            {"workflow_runs": [None]},
            {"workflow_runs": ["text"]},
            {"workflow_runs": [[]]},
        ]
        for page in invalid:
            with self.subTest(page=page), patch("app.github_workflow.workflow_request", return_value=page), self.assertRaises(WorkflowUnavailable):
                matching_retirement_run(self.payload())
