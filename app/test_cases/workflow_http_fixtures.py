import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from flask import Flask


class WorkflowResponse(BytesIO):
    def __init__(self, content, status=200, failure=None):
        super().__init__(content)
        self.status, self.failure, self.read_sizes = status, failure, []

    def read(self, size=-1):
        self.read_sizes.append(size)
        if self.failure:
            raise self.failure
        return super().read(size)


class WorkflowConnection:
    def __init__(self, case, host, timeout):
        self.case, self.host, self.timeout, self.closed = case, host, timeout, False
        self.response = case.responses.pop(0)

    def request(self, method, path, body=None, headers=None):
        self.case.requests.append({"method": method, "path": path, "body": body, "headers": headers})

    def getresponse(self):
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def close(self):
        self.closed = True


class WorkflowHttpCase(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="own-workflow-unit-")
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "credentials.json"
        self.path.write_text(json.dumps({"username": "own-test", "token": "t" * 30}))
        self.path.chmod(0o600)
        self.application = Flask(__name__)
        self.application.config["WEBSITE_GIT_CREDENTIAL_FILE"] = str(self.path)
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.responses, self.requests, self.connections = [], [], []
        selected = patch("app.github_workflow.http.client.HTTPSConnection", side_effect=self.connect)
        selected.start()
        self.addCleanup(selected.stop)

    def connect(self, host, timeout):
        connection = WorkflowConnection(self, host, timeout)
        self.connections.append(connection)
        return connection

    def reply(self, content, status=200, failure=None):
        response = WorkflowResponse(content, status, failure)
        self.responses.append(response)
        return response
