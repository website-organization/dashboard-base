import unittest
from copy import deepcopy

from app.test_coverage_mapping import function_execution


class SourceCoverageMappingCases(unittest.TestCase):
    def test_file_import_context_does_not_prove_execution_of_an_uncalled_function(self):
        contexts = {"1": ["own-import"], "10": ["own-other-test"]}
        report = {
            "files": {
                "app/own.py": {
                    "contexts": contexts,
                    "functions": {
                        "uncalled": {
                            "executed_lines": [],
                            "missing_lines": [20, 21],
                            "missing_branches": [[20, 21]],
                            "summary": {"covered_lines": 0, "missing_lines": 2},
                            "contexts": contexts,
                        }
                    },
                }
            }
        }
        value = function_execution(report, "app/own.py", "uncalled")
        self.assertEqual(value["executed_by"], [])
        self.assertEqual(value["executed_lines"], [])
        self.assertEqual(value["missing_lines"], [20, 21])
        self.assertEqual(value["coverage"]["covered_lines"], 0)
        self.assertTrue(value["available"])

    def test_source_mapping_retains_only_contexts_of_executed_function_body_lines(self):
        report = {
            "files": {
                "app/own.py": {
                    "contexts": {"1": ["own-import"], "10": ["own-unrelated"], "20": ["own-a"], "21": ["own-b", ""]},
                    "functions": {
                        "called": {
                            "executed_lines": [20, 21],
                            "missing_lines": [22],
                            "missing_branches": [[21, 22]],
                            "summary": {"covered_lines": 2, "missing_lines": 1},
                        }
                    },
                }
            }
        }
        original = deepcopy(report)
        value = function_execution(report, "app/own.py", "called")
        self.assertEqual(value["executed_by"], ["own-a", "own-b"])
        self.assertEqual(value["missing_branches"], [[21, 22]])
        self.assertEqual(value["coverage"], {"covered_lines": 2, "missing_lines": 1})
        self.assertEqual(report, original)

    def test_absent_source_or_function_is_unmeasured_instead_of_reported_as_success(self):
        report = {"files": {"app/own.py": {"contexts": {"10": ["own-other-test"]}, "functions": {}}}}
        for path, name in [("app/missing.py", "own"), ("app/own.py", "missing")]:
            with self.subTest(path=path, name=name):
                value = function_execution(report, path, name)
                self.assertFalse(value["available"])
                self.assertIsNone(value["coverage"])
                self.assertEqual(value["executed_by"], [])
