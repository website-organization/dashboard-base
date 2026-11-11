import json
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
        result = subprocess.run([node, str(bundle), identifier], stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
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
