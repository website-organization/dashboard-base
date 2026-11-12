import unittest
from copy import deepcopy
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

from app.job_deferred import JobDeferred


class WorkflowStateCase(unittest.TestCase):
    def setUp(self):
        self.reset()
        for name, handler in [
            ("app.demo_workflow.save_retirement", self.save),
            ("app.demo_workflow.workflow_request", self.request),
            ("app.github_workflow.workflow_request", self.request),
            ("app.demo_workflow.datetime", SimpleNamespace(now=lambda _zone: datetime(2026, 11, 12, 3, tzinfo=UTC))),
        ]:
            selected = patch(name, handler)
            selected.start()
            self.addCleanup(selected.stop)

    def reset(self, state=None):
        self.payload = {"operation": "a" * 32, "publication": {"slug": "own-preview", "commit": "b" * 40, "sequence": 7}, "state": state or {}}
        self.responses, self.calls, self.events = [], [], []

    def save(self, stage, **values):
        self.events.append(("SAVE", stage, deepcopy(values)))
        self.payload["state"] = {**self.payload["state"], **values, "stage": stage}
        return deepcopy(self.payload)

    def request(self, method, path, body=None):
        self.events.append(("HTTP", method, path))
        self.calls.append((method, path, deepcopy(body)))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def run_response(self, identifier=23, **values):
        return {
            "id": identifier,
            "display_title": "Retire demo " + self.payload["operation"],
            "event": "workflow_dispatch",
            "head_branch": "main",
            "status": "completed",
            "conclusion": "success",
            **values,
        }

    def deferred(self, action, reason):
        with self.assertRaises(JobDeferred) as result:
            action()
        self.assertEqual((result.exception.reason, result.exception.delay), (reason, 15))
