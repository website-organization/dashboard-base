import http.client
import json

from app.github_workflow import WorkflowUnavailable, workflow_request
from app.test_cases.workflow_http_fixtures import WorkflowHttpCase

prefix = "/repos/website-organization/bievjucs-websites/actions/"


class WorkflowTransportCases(WorkflowHttpCase):
    def test_workflow_transport_binds_repository_credentials_fixed_host_and_exact_json(self):
        body = {"ref": "main", "inputs": {"slug": "own-preview", "text": "äöü"}}
        response = self.reply(b'{"workflow_run_id":11}', 202)
        self.assertEqual(workflow_request("POST", prefix + "workflows/retire-demo.yml/dispatches", body), {"workflow_run_id": 11})
        connection = self.connections[0]
        request = self.requests[0]
        self.assertEqual((connection.host, connection.timeout, connection.closed), ("api.github.com", 20, True))
        self.assertEqual((request["method"], request["path"]), ("POST", prefix + "workflows/retire-demo.yml/dispatches"))
        self.assertEqual(json.loads(request["body"]), body)
        self.assertEqual(request["headers"]["Authorization"], "Bearer " + "t" * 30)
        self.assertEqual(request["headers"]["Content-Type"], "application/json")
        self.assertEqual(response.read_sizes, [2097153])
        self.reply(b'{"own":true}')
        self.assertEqual(workflow_request("GET", prefix + "runs/11"), {"own": True})
        self.assertIsNone(self.requests[-1]["body"])
        self.assertNotIn("Content-Type", self.requests[-1]["headers"])

    def test_workflow_transport_exact_body_limit_and_malformed_json_never_become_partial_success(self):
        for size in [2097151, 2097152, 2097153]:
            self.reply(b"{}" + b" " * (size - 2))
            with self.subTest(size=size):
                if size > 2097152:
                    with self.assertRaises(WorkflowUnavailable):
                        workflow_request("GET", prefix + "runs/11")
                else:
                    self.assertEqual(workflow_request("GET", prefix + "runs/11"), {})
                self.assertTrue(self.connections[-1].closed)
        for content in [b"{", b"\xff", b'{"own":true}extra']:
            self.reply(content)
            with self.subTest(content=content), self.assertRaises(WorkflowUnavailable) as failed:
                workflow_request("GET", prefix + "runs/11")
            self.assertIsNone(failed.exception.status)
            self.assertTrue(self.connections[-1].closed)
        self.reply(b"", 204)
        self.assertIsNone(workflow_request("POST", prefix + "runs/11/cancel"))
        self.assertTrue(self.connections[-1].closed)

    def test_workflow_http_and_transport_errors_preserve_only_status_and_close_without_retry(self):
        for status in [301, 302, 400, 401, 403, 404, 422, 429, 500, 503]:
            self.reply(b"own-sensitive-provider-body", status)
            before = len(self.requests)
            with self.subTest(status=status), self.assertRaises(WorkflowUnavailable) as failed:
                workflow_request("GET", prefix + "runs/11")
            self.assertEqual(failed.exception.status, status)
            self.assertNotIn("sensitive", str(failed.exception))
            self.assertEqual(len(self.requests), before + 1)
            self.assertTrue(self.connections[-1].closed)
        failures = [OSError("own connection failure"), http.client.BadStatusLine("private"), http.client.IncompleteRead(b"private")]
        for failure in failures:
            self.reply(b"", failure=failure)
            with self.subTest(error=type(failure).__name__), self.assertRaises(WorkflowUnavailable) as failed:
                workflow_request("GET", prefix + "runs/11")
            self.assertIsNone(failed.exception.status)
            self.assertNotIn("private", str(failed.exception))
            self.assertTrue(self.connections[-1].closed)

    def test_workflow_missing_or_unprotected_credentials_and_foreign_scope_never_open_connection(self):
        for changes in [None, "missing", "unsafe", "invalid"]:
            self.application.config["WEBSITE_GIT_CREDENTIAL_FILE"] = str(self.path)
            if changes is None:
                self.application.config["WEBSITE_GIT_CREDENTIAL_FILE"] = None
            elif changes == "missing":
                self.application.config["WEBSITE_GIT_CREDENTIAL_FILE"] = str(self.path.parent / "absent")
            elif changes == "unsafe":
                self.path.chmod(0o644)
            else:
                self.path.chmod(0o600)
                self.path.write_text("invalid")
            with self.subTest(configuration=changes), self.assertRaises(WorkflowUnavailable):
                workflow_request("GET", prefix + "runs/11")
            self.assertFalse(self.connections)
        self.path.write_text(json.dumps({"username": "own-test", "token": "t" * 30}))
        for method, path in [("DELETE", prefix + "runs/11"), ("GET", "https://api.github.com" + prefix), ("GET", "/repos/foreign/repo/actions/")]:
            with self.subTest(method=method, path=path), self.assertRaises(ValueError):
                workflow_request(method, path)
            self.assertFalse(self.connections)
