import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from app.site_health_process import collect_site_health
from app.source_http import SourceUnavailable
from app.source_process import collect_public_source
from app.test_cases.source_fixtures import source_page
from integration.process_fixtures import NativeProcessCase, descendant_program


class ActualWebsiteProbeProcessCases(NativeProcessCase):
    def setUp(self):
        super().setUp()
        self.url = "https://own-probe.example.invalid/"

    def test_actual_source_and_health_modules_reject_malformed_requests_without_network_or_stdout_data(self):
        for module in ["app.source_process", "app.site_health_process"]:
            for body in [b"{", b"[]", b"null", b"{}", b'{"url":"file:///own"}', b'{"url":true}']:
                with self.subTest(module=module, request=body):
                    result = subprocess.run(
                        [sys.executable, "-m", module],
                        input=body,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        cwd=Path.cwd(),
                        env=self.environment,
                        timeout=10,
                        check=False,
                    )
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b"", None))

    def test_actual_owned_child_pipes_deliver_complete_source_and_health_json_from_explicit_fixture_programs(self):
        page = {**source_page("<p>Own source</p>", self.url), "aliases": [self.url]}
        source = {"source_url": self.url, "pages": [page]}
        probe = {"status": 200, "html": True, "location": "", "release": "own", "content_sha256": "a" * 64}
        health = {
            "status": "PASSED",
            "failures": [],
            "responses": {
                "http": {**probe, "status": 308, "location": self.url},
                "https": probe,
                "https_anonymous": probe,
            },
        }
        original = subprocess.Popen
        for module, operation, expected in [
            ("app.source_process", collect_public_source, source),
            ("app.site_health_process", collect_site_health, health),
        ]:
            program = "import json,sys\nrequest=json.load(sys.stdin)\nassert request['url']==" + repr(self.url) + "\n"
            program += "sys.stdout.write(" + repr(json.dumps(expected)) + ")\n"

            def launch(command, program=program, **options):
                return original([sys.executable, "-c", program], **options)

            with self.subTest(module=module), patch(module + ".subprocess.Popen", side_effect=launch):
                self.assertEqual(operation(self.url), expected)

    def test_actual_source_and_health_timeouts_kill_and_reap_only_their_owned_child_groups(self):
        original = subprocess.Popen
        for module, operation in [("app.source_process", collect_public_source), ("app.site_health_process", collect_site_health)]:
            record = self.directory / "own-children.json"
            record.unlink(missing_ok=True)
            program = "import os\nos.chdir(" + repr(str(self.directory)) + ")\n" + descendant_program()

            def launch(command, program=program, **options):
                return original([sys.executable, "-c", program], **options)

            with self.subTest(module=module), patch(module + ".subprocess.Popen", side_effect=launch):
                if module == "app.source_process":
                    with self.assertRaises(SourceUnavailable):
                        operation(self.url, timeout=1)
                else:
                    self.assertEqual(operation(self.url, timeout=1), {"status": "FAILED", "failures": ["TIMEOUT"], "responses": {}})
            self.assertNotEqual(json.loads(record.read_text())["group"], os.getpgrp())
            self.own_children(record)
