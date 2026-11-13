import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path


class FrontendCases(unittest.TestCase):
    def exercise(self, identifier):
        node = shutil.which("node")
        root = Path(__file__).resolve().parents[2]
        bundle = root / "dist/units/frontend-units.mjs"
        if not bundle.is_file():
            bundle = root / "unit-assets/frontend-units.mjs"
        self.assertIsNotNone(node, "Node-Laufzeit für Frontend-Logik fehlt")
        self.assertTrue(bundle.is_file(), "Frontend-Unit-Bundle fehlt; just build-unit-frontend ausführen")
        environment = {"PATH": os.defpath, "LANG": "C.UTF-8", "TZ": "UTC"}
        if os.environ.get("DASHBOARD_FRONTEND_COVERAGE") == "1":
            directory = root / ".local/test-reports/frontend/native"
            directory.mkdir(parents=True, exist_ok=True)
            environment["NODE_V8_COVERAGE"] = str(directory)
        result = subprocess.run([node, str(bundle), identifier], env=environment, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        report = json.loads(result.stdout)
        self.assertTrue(report["cases"], "Keine Frontend-Eingabefälle ausgeführt")
        for entry in report["cases"]:
            with self.subTest(case=entry["name"]):
                self.assertEqual(entry["status"], "PASSED", entry["message"])

    def test_client_bodies(self):
        self.exercise("client-bodies")

    def test_client_responses(self):
        self.exercise("client-responses")

    def test_frontend_formatting(self):
        self.exercise("frontend-formatting")

    def test_calendar_ranges(self):
        self.exercise("calendar-ranges")

    def test_website_deadlines(self):
        self.exercise("website-deadlines")

    def test_job_times(self):
        self.exercise("job-times")

    def test_health_descriptions(self):
        self.exercise("health-descriptions")

    def test_upload_boundaries(self):
        self.exercise("upload-boundaries")

    def test_payment_descriptions(self):
        self.exercise("payment-descriptions")

    def test_customer_stage_rules(self):
        self.exercise("customer-stage-rules")

    def test_table_state_isolation(self):
        self.exercise("table-state-isolation")

    def test_table_state_recovery(self):
        self.exercise("table-state-recovery")

    def test_live_lead_measurement(self):
        self.exercise("live-lead-measurement")

    def test_live_lead_progress_files(self):
        self.exercise("live-lead-progress-files")

    def test_software_release_values(self):
        self.exercise("software-release-values")

    def test_software_version_snapshots(self):
        self.exercise("software-version-snapshots")

    def test_browser_failure_codes(self):
        self.exercise("browser-failure-codes")

    def test_browser_video_contract(self):
        self.exercise("browser-video-contract")

    def test_website_file_scope(self):
        self.exercise("website-file-scope")

    def test_interactive_update_cycles(self):
        self.exercise("interactive-update-cycles")
