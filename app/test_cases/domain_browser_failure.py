import base64
import unittest
from datetime import UTC, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app.mock_browser_failures import BrowserStepFailure, proof_failure_code
from app.mock_browser_proof import browser_proof


class DomainBrowserFailureCases(unittest.TestCase):
    def test_browser_failure_reasons_are_bounded_codes_and_never_include_untrusted_exception_messages(self):
        for message, code in [
            ("Vollständiger Browsernachweis fehlt", "BROWSER_PROOF_FIELDS_INVALID"),
            ("Browsernachweis gehört zu einem anderen Testschritt", "BROWSER_PROOF_IDENTITY_INVALID"),
            ("Screenshot enthält kein begrenztes JPEG", "BROWSER_PROOF_IMAGE_INVALID"),
            ("Browserprüfung ist nicht vollständig bestanden", "BROWSER_PROOF_INCOMPLETE"),
        ]:
            with self.subTest(known=code):
                self.assertEqual(proof_failure_code(ValueError(message)), code)
        for error in [ValueError("Own-private-secret/path?token=own"), TypeError("own private details"), OSError("own-key"), ValueError()]:
            with self.subTest(untrusted_type=type(error).__name__, message=str(error)):
                self.assertEqual(proof_failure_code(error), "BROWSER_PROOF_INVALID")
        for code in ["DOMAIN_DNS_REQUEST_REJECTED", "X", "X" * 80]:
            with self.subTest(valid_code=code):
                failure = BrowserStepFailure(code)
                self.assertIsInstance(failure, ValueError)
                self.assertEqual((failure.code, str(failure)), (code, code))
        for value in [None, True, 12, [], {}, "", "own-private-secret", "SECRET TOKEN", "PRIVATE\nTOKEN", "X" * 81]:
            with self.subTest(invalid_code=value):
                failure = BrowserStepFailure(value)
                self.assertEqual((failure.code, str(failure)), ("BROWSER_STEP_FAILED", "BROWSER_STEP_FAILED"))

    def test_domain_failure_image_is_admin_report_evidence_and_never_a_successful_or_foreign_operation_image(self):
        timestamp = datetime(2026, 11, 12, 11, tzinfo=UTC)
        image = BytesIO()
        Image.new("RGB", (1440, 600), "white").save(image, "JPEG")
        task = SimpleNamespace(
            id="1" * 32,
            case_id=1,
            operation="domain",
            version="29:" + "a" * 40 + ":75",
            created_at=timestamp,
            expires_at=timestamp + timedelta(minutes=5),
        )
        value = {
            "id": task.id,
            "runId": "2" * 32,
            "caseId": 1,
            "operation": "domain",
            "version": task.version,
            "status": "FAILED",
            "checkedAt": timestamp.isoformat(),
            "checks": [],
            "error": "DOMAIN_SAVE_REJECTED",
            "images": [{"name": "domain-failed", "content": base64.b64encode(image.getvalue()).decode()}],
        }
        with patch("app.mock_browser_proof.datetime", wraps=datetime) as clock:
            clock.now.return_value = timestamp
            with self.subTest(actual_failed_domain_image=True):
                self.assertEqual(browser_proof(value, task, "2" * 32), value)
            with self.subTest(fake_success=True), self.assertRaises(ValueError):
                browser_proof({**value, "status": "PASSED", "error": None, "checks": ["real_dns_checked"]}, task, "2" * 32)
            with self.subTest(foreign_operation=True), self.assertRaises(ValueError):
                task.operation = "order"
                browser_proof({**value, "operation": "order"}, task, "2" * 32)
            with self.subTest(foreign_case=True), self.assertRaises(ValueError):
                task.operation = "domain"
                browser_proof({**value, "caseId": 2}, task, "2" * 32)
