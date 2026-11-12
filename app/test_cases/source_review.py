import unittest
from copy import deepcopy

from app.source_review import source_review


class SourceReviewCases(unittest.TestCase):
    def setUp(self):
        self.key = ("dashboard-base", "app/own.py", "own_function")
        self.function = {
            "repository": self.key[0],
            "path": self.key[1],
            "function": self.key[2],
            "behavior_plans": ["own-behavior"],
            "separate_execution_evidence": {
                "unit": {"available": True, "executed_lines": [20], "executed_by": ["own-test"], "missing_lines": [], "missing_branches": []}
            },
        }
        self.reviews = {
            self.key: {
                "hashes": {"app/own.py": "a" * 64, "app/test_cases/own.py": "b" * 64},
                "reason": "Own concrete assertion review",
                "limits": ["Own explicit controlled boundary"],
                "evidence": {"unit": [{"id": "own-test", "cases": 2}]},
            }
        }
        self.hashes = {(self.key[0], path): digest for path, digest in self.reviews[self.key]["hashes"].items()}
        cases = [{"status": "PASSED"} for _ in range(2)]
        self.reports = {"unit": {"status": "PASSED", "checks": [{"id": "own-test", "status": "PASSED", "cases": cases}]}}
        self.reports["unit"].update(source_hashes=deepcopy(self.reviews[self.key]["hashes"]), sources_unchanged=True)

    def evaluate(self):
        return source_review(self.function, self.reviews, self.hashes, self.reports)

    def test_source_review_requires_passing_explicit_cases_and_executed_function_body_context(self):
        original = deepcopy((self.function, self.reviews, self.hashes, self.reports))
        self.assertEqual(self.evaluate()["status"], "REVIEWED_WITH_RECORDED_LIMITS")
        self.assertEqual((self.function, self.reviews, self.hashes, self.reports), original)
        for change in [
            "missing-check",
            "failed-report",
            "failed-check",
            "skipped-case",
            "empty-cases",
            "too-few-cases",
            "duplicate-check",
            "import-only",
            "stale-run-hash",
            "sources-changed-during-run",
        ]:
            function, reviews, hashes, reports = deepcopy(original)
            checks = reports["unit"]["checks"]
            if change == "missing-check":
                reports["unit"]["checks"] = []
            elif change == "failed-report":
                reports["unit"]["status"] = "FAILED"
            elif change == "failed-check":
                checks[0]["status"] = "FAILED"
            elif change == "skipped-case":
                checks[0]["cases"][0]["status"] = "SKIPPED"
            elif change in {"empty-cases", "too-few-cases"}:
                checks[0]["cases"] = [] if change == "empty-cases" else [{"status": "PASSED"}]
            elif change == "duplicate-check":
                checks.append(deepcopy(checks[0]))
            elif change == "stale-run-hash":
                reports["unit"]["source_hashes"]["app/own.py"] = "f" * 64
            elif change == "sources-changed-during-run":
                reports["unit"]["sources_unchanged"] = False
            else:
                function["separate_execution_evidence"]["unit"]["executed_lines"] = []
            with self.subTest(change=change):
                self.assertEqual(source_review(function, reviews, hashes, reports)["status"], "REVIEW_EVIDENCE_INCOMPLETE")

    def test_source_review_invalidates_changed_or_missing_business_and_assertion_sources(self):
        for path in ["app/own.py", "app/test_cases/own.py"]:
            for missing in [False, True]:
                hashes = deepcopy(self.hashes)
                if missing:
                    hashes.pop((self.key[0], path))
                else:
                    hashes[(self.key[0], path)] = "f" * 64
                with self.subTest(path=path, missing=missing):
                    self.assertEqual(source_review(self.function, self.reviews, hashes, self.reports)["status"], "REVIEW_OUTDATED")

    def test_source_review_preserves_function_identity_recorded_limits_and_unresolved_branch_status(self):
        self.assertEqual(self.evaluate()["decision"]["limits"], ["Own explicit controlled boundary"])
        function = {**self.function, "function": "other_function"}
        self.assertEqual(source_review(function, self.reviews, self.hashes, self.reports)["status"], "PARTIAL_BEHAVIOR_REVIEW")
        self.assertEqual(
            source_review({**function, "behavior_plans": []}, self.reviews, self.hashes, self.reports)["status"], "REQUIRES_BEHAVIOR_REVIEW"
        )
        for change in ["reason", "coverage", "unexecuted-test", "boolean-coverage-waiver"]:
            function, reviews = deepcopy((self.function, self.reviews))
            if change == "reason":
                reviews[self.key]["reason"] = ""
            elif change == "coverage":
                function["separate_execution_evidence"]["unit"]["missing_branches"] = [[20, 21]]
            elif change == "boolean-coverage-waiver":
                reviews[self.key]["uncovered_reason"] = True
            else:
                function["separate_execution_evidence"]["unit"]["executed_by"] = ["other-test"]
            with self.subTest(change=change):
                self.assertEqual(source_review(function, reviews, self.hashes, self.reports)["status"], "REVIEW_EVIDENCE_INCOMPLETE")
        self.reviews[self.key]["limits"] = []
        self.assertEqual(self.evaluate()["status"], "REVIEWED")
        function = deepcopy(self.function)
        function["separate_execution_evidence"]["unit"]["missing_branches"] = [[20, 21]]
        self.reviews[self.key]["uncovered_reason"] = "Own generated-input invariant is separately asserted by the caller"
        with self.subTest(case="explicitly-documented-uncovered-branch"):
            self.assertEqual(source_review(function, self.reviews, self.hashes, self.reports)["status"], "REVIEWED_WITH_RECORDED_LIMITS")
