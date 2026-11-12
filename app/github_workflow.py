import http.client
import json
from datetime import datetime
from urllib.parse import urlencode

from flask import current_app

from app.git_credential_helper import credential_response


class WorkflowUnavailable(RuntimeError):
    def __init__(self, status=None):
        self.status = status
        super().__init__("GitHub-Bereinigungsworkflow ist nicht verfügbar")


def workflow_request(method, path, body=None):
    location = current_app.config.get("WEBSITE_GIT_CREDENTIAL_FILE")
    if not location:
        raise WorkflowUnavailable()
    query = "protocol=https\nhost=github.com\npath=website-organization/bievjucs-websites.git\n\n"
    try:
        access = credential_response(location, "get", query)
        token = dict(line.split("=", 1) for line in access.splitlines() if "=" in line)["password"]
    except (OSError, ValueError, KeyError):
        raise WorkflowUnavailable() from None
    prefix = "/repos/website-organization/bievjucs-websites/actions/"
    if method not in {"GET", "POST"} or not path.startswith(prefix):
        raise ValueError("Nur der zugeordnete Website-Workflow darf angesprochen werden")
    connection = http.client.HTTPSConnection("api.github.com", timeout=20)
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
        "User-Agent": "WebsiteProject-DemoLifecycle/1.0",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        connection.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        response = connection.getresponse()
        content = response.read(2097153)
        if response.status not in {200, 201, 202, 204}:
            raise WorkflowUnavailable(response.status)
        if len(content) > 2097152:
            raise WorkflowUnavailable()
        return json.loads(content) if content else None
    except (OSError, http.client.HTTPException, ValueError):
        raise WorkflowUnavailable() from None
    finally:
        connection.close()


def matching_retirement_run(payload):
    started = datetime.fromisoformat(payload["state"]["dispatch_started_at"])
    excluded = payload["state"].get("failed_runs", [])
    for page in range(1, 11):
        query = urlencode(
            {"event": "workflow_dispatch", "branch": "main", "per_page": 100, "page": page, "created": ">=" + started.isoformat(timespec="seconds")}
        )
        path = "/repos/website-organization/bievjucs-websites/actions/workflows/retire-demo.yml/runs?" + query
        values = workflow_request("GET", path)
        if (
            not isinstance(values, dict)
            or not isinstance(values.get("workflow_runs"), list)
            or any(not isinstance(run, dict) for run in values["workflow_runs"])
        ):
            raise WorkflowUnavailable()
        matches = [
            run["id"]
            for run in values["workflow_runs"]
            if run.get("display_title") == "Retire demo " + payload["operation"]
            and type(run.get("id")) is int
            and run["id"] > 0
            and run["id"] not in excluded
        ]
        if matches:
            return max(matches)
        if len(values["workflow_runs"]) < 100:
            return None
    raise WorkflowUnavailable()
