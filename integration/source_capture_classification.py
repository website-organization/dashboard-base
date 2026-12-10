from unittest import TestCase

from app.website_capture_findings import capture_findings


class SourceCaptureClassificationCases(TestCase):
    def test_confirmed_404_request_is_documented_but_unconfirmed_resource_loss_stays_open(self):
        url = "https://own.example.invalid/arrow.gif"
        finding = {"kind": "RESOURCE_MISSING", "value": {"url": url, "status": "MISSING"}}
        state = {
            "original_resources": {"responses": {url: {"status": "UNAVAILABLE", "http_status": 404}}},
            "original_audit": {"pages": {"0": {"findings": [finding]}}},
        }
        result = capture_findings(state)
        self.assertEqual((result[0]["status"], result[0]["classification"]), ("DOCUMENTED", "ORIGINAL_RESOURCE_UNAVAILABLE"))
        state["original_resources"]["responses"][url]["http_status"] = 503
        self.assertEqual(capture_findings(state)[0]["status"], "OPEN")

    def test_replay_script_error_does_not_claim_missing_intent_or_hide_missing_content(self):
        summary = {
            "capture_scope": "FUNCTION_INTENT",
            "intent_complete": True,
            "findings": [
                {"kind": "RENDER_ERROR", "value": "ORIGINAL_SCRIPT_ERROR: Own archived script failed"},
                {"kind": "RENDERED_TEXT_NOT_CAPTURED", "value": "Own missing content"},
            ],
        }
        state = {"original_audit": {"pages": {"0": summary}}}
        result = capture_findings(state)
        self.assertEqual([entry["status"] for entry in result], ["DOCUMENTED", "OPEN"])
        self.assertEqual(result[0]["classification"], "ORIGINAL_REPLAY_ERROR")
        summary["intent_complete"] = False
        self.assertEqual(capture_findings(state)[0]["status"], "OPEN")
        summary.pop("capture_scope")
        self.assertEqual(capture_findings(state)[0]["status"], "OPEN")
