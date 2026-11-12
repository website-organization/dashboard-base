import base64
import unittest
from datetime import UTC, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app.mock_browser_proof import browser_proof


class DomainBrowserFailureCases(unittest.TestCase):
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
