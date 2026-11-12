import http.client
import json
import os
import shlex
import subprocess
import sys
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from app.controller_test_source import controller_module
from app.test_cases.controller_values import archive_package, domain_record


class ControllerProcessCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-controller-process-")))
        self.transfer = controller_module("production_transfer")
        self.routes = controller_module("domain_files")
        self.capacity = controller_module("hosting_capacity")
        self.error = controller_module("domain_registry").DomainConfigurationError
        self.archive, descriptor = archive_package(self.root)
        self.record = domain_record(artifact=descriptor)
        self.storage, self.state, self.routing, self.status = [self.root / name for name in ["storage", "state", "routing", "status"]]
        for directory in [self.storage, self.state, self.routing, self.status]:
            directory.mkdir(mode=0o700)
        self.route = self.routing / "customer-domains.yaml"
        self.route.write_text("{}\n")
        self.route.chmod(0o644)
        self.foreign = self.storage / "own-other-customer"
        self.foreign.mkdir()
        (self.foreign / "index.html").write_bytes(b"Own unrelated version must remain")
        self.environment = {
            "DOMAIN_PRODUCTION_STORAGE_DIRECTORY": str(self.storage),
            "HOSTING_SERVER_ID": "server1",
            "CREDENTIALS_DIRECTORY": str(self.root / "inert-credentials"),
            "DOMAIN_EXPORT_SSH_CONFIG": str(self.root / "inert-export.conf"),
        }
        self.enterContext(patch.dict(os.environ, self.environment))
        self.responses, self.requests, self.transfers = [], [], []
        fixture = self

        class AuthorizationHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                fixture.requests.append(self.path)
                self.send_response(fixture.responses.pop(0) if fixture.responses else 503)
                self.end_headers()

            def log_message(self, format, *arguments):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), AuthorizationHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), thread.join(timeout=5)))

        def local_http(host, timeout):
            self.assertEqual((host, timeout), ("kunden.bievjucs-websites.de", 15))
            return http.client.HTTPConnection(*server.server_address, timeout=timeout)

        self.enterContext(patch.object(self.capacity.http.client, "HTTPSConnection", side_effect=local_http))
        native_run = subprocess.run

        def local_transfer(command, **options):
            self.assertEqual(
                command,
                [
                    "sftp",
                    "-F",
                    self.environment["DOMAIN_EXPORT_SSH_CONFIG"],
                    "-i",
                    str(self.root / "inert-credentials/preview-export-key"),
                    "-b",
                    "-",
                    "dashboard-preview-export",
                ],
            )
            verb, remote, destination = shlex.split(options["input"])
            artifact = self.record["artifact"]
            self.assertEqual((verb, remote), ("get", f"/artifacts/{artifact['slug']}/{artifact['sequence']:012d}-{artifact['commit']}.tar"))
            self.assertTrue(Path(destination).is_relative_to(self.storage / ".incoming"))
            self.transfers.append(destination)
            return native_run(
                [sys.executable, "-c", "import shutil,sys; shutil.copyfile(sys.argv[1],sys.argv[2])", str(self.archive), destination],
                text=options["text"],
                capture_output=options["capture_output"],
                timeout=options["timeout"],
            )

        self.enterContext(patch.object(self.transfer.subprocess, "run", side_effect=local_transfer))

    def reconcile(self):
        return self.routes.reconcile_files({"a" * 64: self.record}, "c" * 40, self.status, self.routing, self.state)

    def release(self):
        artifact = self.record["artifact"]
        return self.storage / artifact["slug"] / "releases" / f"{artifact['sequence']:012d}-{artifact['commit']}"

    def assert_no_activation(self):
        self.assertEqual(self.route.read_text(), "{}\n")
        self.assertEqual(list(self.status.iterdir()), [])
        self.assertEqual(list((self.storage / ".incoming").iterdir()), [])
        self.assertEqual((self.foreign / "index.html").read_bytes(), b"Own unrelated version must remain")

    def assert_active(self):
        self.assertEqual(self.reconcile(), {"applied": 1, "failed": 0})
        self.assertEqual(
            json.loads(self.route.read_text())["http"]["routers"]["customer-" + "a" * 64], self.routes.domain_route(self.record["hostname"])
        )
        self.assertEqual(json.loads((self.status / ("a" * 64 + ".json")).read_text())["status"], "APPLIED")
        self.assertEqual((self.release() / "index.html").read_bytes(), b"<h1>Own isolated website</h1>")
        self.assertEqual((self.foreign / "index.html").read_bytes(), b"Own unrelated version must remain")
