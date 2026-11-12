import base64
import unittest
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app.mock_browser_proof import browser_proof
from app.mock_video_evidence import video_evidence_required


class BrowserVideoProofCases(unittest.TestCase):
    def test_updated_website_cannot_pass_without_actual_video_upload_integrity_and_playback_evidence(self):
        timestamp = datetime(2026, 11, 12, 13, tzinfo=UTC)
        cases = {
            "update": {"actual_portal_update_submitted", "actual_portal_image_uploaded", "actual_portal_video_uploaded"},
            "updated-preview": {
                *(f"{mode}_{name}" for mode in ["desktop", "mobile"] for name in ["navigation", "layout", "media", "functions"]),
                "uploaded_image_preserved",
                "job_offer_rendered",
                "uploaded_video_preserved",
                "uploaded_video_playable",
            },
            "updated-live": {
                "live_page_desktop_mobile",
                "uploaded_image_preserved",
                "job_offer_rendered",
                "uploaded_video_preserved",
                "uploaded_video_playable",
            },
        }
        with patch("app.mock_browser_proof.datetime", wraps=datetime) as clock:
            clock.now.return_value = timestamp
            for operation, checks in cases.items():
                task = SimpleNamespace(
                    id="1" * 32,
                    case_id=1,
                    operation=operation,
                    version="30:" + "a" * 40 + ":76",
                    created_at=timestamp,
                    expires_at=timestamp + timedelta(minutes=5),
                )
                names = (
                    ["portal-update-requested"]
                    if operation == "update"
                    else [("preview" if operation == "updated-preview" else "live") + "-" + mode for mode in ["desktop", "mobile"]]
                )
                images = []
                for name in names:
                    image = BytesIO()
                    Image.new("RGB", (320 if name.endswith("-mobile") else 1440, 600), "white").save(image, "JPEG")
                    images.append({"name": name, "content": base64.b64encode(image.getvalue()).decode()})
                proof = {
                    "id": task.id,
                    "runId": "2" * 32,
                    "caseId": 1,
                    "operation": operation,
                    "version": task.version,
                    "status": "PASSED",
                    "checkedAt": timestamp.isoformat(),
                    "checks": sorted(checks),
                    "error": None,
                    "images": images,
                }
                with self.subTest(complete=operation):
                    self.assertEqual(browser_proof(proof, task, "2" * 32, video_required=True), proof)
                legacy = {**proof, "checks": sorted(check for check in checks if "video" not in check)}
                with self.subTest(legacy_image_only=operation):
                    self.assertEqual(browser_proof(legacy, task, "2" * 32), legacy)
                for missing in sorted(check for check in checks if "video" in check):
                    with self.subTest(operation=operation, missing=missing), self.assertRaises(ValueError):
                        browser_proof({**proof, "checks": sorted(checks - {missing})}, task, "2" * 32, video_required=True)
                with self.subTest(failed_video=operation):
                    failed = {**proof, "status": "FAILED", "checks": [], "images": [], "error": "UPLOADED_VIDEO_NOT_PLAYING"}
                    self.assertEqual(browser_proof(failed, task, "2" * 32, video_required=True), failed)

    def test_new_video_evidence_version_is_exact_and_legacy_reports_never_gain_video_coverage(self):
        for report, expected in [({}, False), ({"scenario": "website-flow"}, False), ({"video_evidence_version": 1}, True)]:
            with self.subTest(report=report):
                before = deepcopy(report)
                self.assertIs(video_evidence_required(report), expected)
                self.assertEqual(report, before)
        for report in [None, [], *({"video_evidence_version": version} for version in [None, True, False, 0, 2, "1", [], {}])]:
            with self.subTest(invalid_report=report), self.assertRaises(ValueError):
                video_evidence_required(report)
