from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.source_capture_enrichment import enrich_captured_page
from app.source_http import SourceHttpError, SourceUnavailable
from app.website_capture_findings import capture_findings


class SourceEnrichmentFindingCases(TestCase):
    def capture(self, error):
        page = {"url": "https://own.invalid/", "capture_steps": ["styles"]}
        checkpoints = []
        with patch("app.source_capture_enrichment.collect_scripts", side_effect=error):
            enrich_captured_page(page, SimpleNamespace(executor=None), float("inf"), ({}, {}, {}, {}, {}), lambda: checkpoints.append(deepcopy(page)))
        source = {"pages": [page], "capture_findings": [page["url"] + ": " + error for error in page["capture_errors"]]}
        return page, checkpoints, capture_findings({"source_intent_policy": 1, "source": source})

    def test_resource_failures_and_dependencies_are_documented_by_kind(self):
        for error in (SourceHttpError(429), SourceHttpError(503), SourceUnavailable("Eine neue Ressourcenmeldung")):
            with self.subTest(error=str(error)):
                page, checkpoints, findings = self.capture(error)
                self.assertEqual(page["capture_issues"][0]["kind"], "RESOURCE_UNAVAILABLE")
                self.assertEqual([issue["kind"] for issue in page["capture_issues"]][1:], ["DEPENDENCY_UNAVAILABLE"] * 3)
                self.assertEqual(checkpoints[0]["capture_issues"][0]["kind"], "RESOURCE_UNAVAILABLE")
                self.assertEqual(len(findings), 4)
                self.assertEqual({finding["status"] for finding in findings}, {"DOCUMENTED"})

    def test_execution_errors_stay_open_even_with_a_resource_error_message(self):
        page, _, findings = self.capture(ValueError("Website konnte nicht vollständig eingelesen werden"))
        self.assertEqual(page["capture_issues"][0]["kind"], "EXECUTION_ERROR")
        self.assertEqual(findings[0]["status"], "OPEN")
        self.assertEqual([finding["status"] for finding in findings][1:], ["DOCUMENTED"] * 3)

    def test_saved_http_dns_timeout_and_script_limits_are_supported(self):
        messages = [
            "Website antwortet mit HTTP 404",
            "Website antwortet mit HTTP 429",
            "Website antwortet mit HTTP 503",
            "Website-DNS nicht verfügbar",
            "Website-Zeitlimit überschritten",
            "Website-Antwort ist unvollständig",
            "Website-Antwort ist zu groß",
            "Zu viele Website-Weiterleitungen",
            "Verknüpftes Website-Skript besitzt keinen JavaScript-Inhaltstyp",
            "Website-Skript konnte nicht eingelesen werden",
            "Website-Skripte sind insgesamt zu umfangreich",
        ]
        source = {"capture_findings": ["https://own.invalid/: scripts: " + message for message in messages]}
        findings = capture_findings({"source_intent_policy": 1, "source": source})
        self.assertEqual(len(findings), len(messages))
        self.assertEqual({finding["status"] for finding in findings}, {"DOCUMENTED"})
        self.assertEqual({finding["status"] for finding in capture_findings({"source": source})}, {"OPEN"})

    def test_browser_failures_and_unprocessed_pages_stay_open(self):
        state = {
            "source_intent_policy": 1,
            "source": {"capture_pending": ["https://own.invalid/pending"]},
            "original_audit": {"failures": {"0": {"reason": "Browserprozess abgestürzt"}}},
        }
        findings = capture_findings(state)
        self.assertEqual(len(findings), 2)
        self.assertEqual({finding["status"] for finding in findings}, {"OPEN"})
