import hashlib
import unittest
from copy import deepcopy

from app.media_test_report import valid_media_report


def complete_report():
    source = "class OwnCases:\n def test_first(self): pass\n def test_second(self): pass\n"
    payload = {"test_sources": {"integration/own.py": source}, "app_sources": {"app/own.py": "a" * 64}}
    report = {
        "classification": "INTEGRATION_WITH_REAL_PDF_VIDEO_TOOLS",
        "status": "PASSED",
        "app_sources": dict(payload["app_sources"]),
        "test_sources": {"integration/own.py": hashlib.sha256(source.encode()).hexdigest()},
        "checks": [
            {"id": "integration.own.OwnCases.test_" + name, "status": "PASSED", "duration_ms": 1, "cases": [], "errors": []}
            for name in ["first", "second"]
        ],
        "coverage": {"files": {}, "totals": {}},
        "tools": dict.fromkeys(["ffmpeg", "ffprobe", "pdfinfo", "pdftotext", "pdftoppm"], "own-tool-version"),
    }
    return report, payload


class MediaReportProtocolCases(unittest.TestCase):
    def test_complete_success_and_genuine_failure_remain_distinct(self):
        report, payload = complete_report()
        self.assertTrue(valid_media_report(report, payload))
        report["checks"][0].update(status="FAILED", errors=["Own actual failure"])
        self.assertFalse(valid_media_report(report, payload))
        report["status"] = "FAILED"
        self.assertTrue(valid_media_report(report, payload))

    def test_missing_duplicate_unknown_and_forged_success_are_rejected(self):
        original, payload = complete_report()
        changes = [
            {"checks": []},
            {"checks": "not a list"},
            {"checks": original["checks"][:1]},
            {"checks": [original["checks"][0], original["checks"][0]]},
            {"checks": [{**original["checks"][0], "id": "integration.other.test"}, original["checks"][1]]},
            {"status": "FAILED"},
            {"coverage": None},
            {"tools": {}},
            {"app_sources": {}},
            {"test_sources": {}},
        ]
        for change in changes:
            with self.subTest(field=next(iter(change))):
                self.assertFalse(valid_media_report({**deepcopy(original), **change}, payload))

    def test_malformed_check_and_skipped_case_cannot_pass(self):
        original, payload = complete_report()
        for change in [
            {"duration_ms": True},
            {"duration_ms": -1},
            {"duration_ms": "1"},
            {"errors": ["Own error"]},
            {"cases": [{"status": "SKIPPED"}]},
            {"cases": [{"status": "FAILED"}]},
            {"cases": "not cases"},
            {"status": "SKIPPED"},
            {"status": []},
            {"errors": [1]},
        ]:
            with self.subTest(change=change):
                report = deepcopy(original)
                report["checks"][0].update(change)
                self.assertFalse(valid_media_report(report, payload))
