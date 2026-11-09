from datetime import timedelta
from urllib.parse import urlencode

from app.database import database
from app.github_workflow import WorkflowUnavailable, workflow_request
from app.job_deferred import JobDeferred
from app.mock_run_state import owned_run_site


def wait_mock_publication_ci(case_id):
    case, run, _, _ = owned_run_site(case_id)
    required = set(case.report["reset_source"]["build_commits"])
    if case.report["reset_source"]["commit"]:
        required.add(case.report["reset_source"]["commit"])
    database.session.rollback()
    found, active = set(), False
    for page in range(1, 11):
        query = urlencode(
            {
                "branch": "main",
                "event": "push",
                "per_page": 100,
                "page": page,
                "created": ">=" + (run.created_at - timedelta(seconds=5)).isoformat(timespec="seconds"),
            }
        )
        response = workflow_request("GET", "/repos/website-organization/bievjucs-websites/actions/workflows/publish.yaml/runs?" + query)
        if not isinstance(response, dict) or not isinstance(response.get("workflow_runs"), list):
            raise WorkflowUnavailable()
        for workflow in response["workflow_runs"]:
            if not isinstance(workflow, dict) or workflow.get("head_branch") != "main" or workflow.get("event") != "push":
                raise WorkflowUnavailable()
            if workflow.get("status") != "completed":
                active = True
            if workflow.get("head_sha") in required and workflow.get("status") == "completed":
                found.add(workflow["head_sha"])
                if workflow.get("conclusion") != "success":
                    raise ValueError("Website-CI für eigenen Mock-Build oder Reset ist fehlgeschlagen")
        if len(response["workflow_runs"]) < 100:
            break
    else:
        raise WorkflowUnavailable()
    if active or found != required:
        raise JobDeferred("MOCK_SCENARIO_PENDING", 15)
