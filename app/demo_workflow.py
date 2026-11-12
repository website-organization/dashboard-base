from datetime import UTC, datetime

from app.demo_retirement import save_retirement
from app.github_workflow import WorkflowUnavailable, matching_retirement_run, workflow_request
from app.job_deferred import JobDeferred


def retirement_workflow(payload, cancel=False):
    state = payload["state"]
    run_id = state.get("workflow_run_id")
    prefix = "/repos/website-organization/bievjucs-websites/actions/"
    if run_id is None and state.get("dispatch_started_at"):
        run_id = matching_retirement_run(payload)
        if run_id is None:
            raise JobDeferred("DEMO_WORKFLOW_REGISTRATION_PENDING", 15)
        payload = save_retirement("WORKFLOW_IDENTIFIED", workflow_run_id=run_id)
        state = payload["state"]
    if run_id is None:
        if cancel:
            return False
        publication = payload["publication"]
        payload = save_retirement("WORKFLOW_REQUESTED", dispatch_started_at=datetime.now(UTC).isoformat())
        inputs = {
            "slug": publication["slug"],
            "commit": publication["commit"],
            "sequence": str(publication["sequence"]),
            "operation": payload["operation"],
            "confirmation": f"PURGE:{publication['slug']}:{publication['sequence']}:{publication['commit']}",
        }
        try:
            response = workflow_request(
                "POST", prefix + "workflows/retire-demo.yml/dispatches", {"ref": "main", "inputs": inputs, "return_run_details": True}
            )
        except WorkflowUnavailable as error:
            if error.status in {400, 401, 403, 404, 422, 429}:
                save_retirement(f"WORKFLOW_REJECTED_{error.status}", dispatch_started_at=None)
            else:
                save_retirement("WORKFLOW_SUBMISSION_UNCERTAIN")
            raise
        run_id = response.get("workflow_run_id") if isinstance(response, dict) else None
        if run_id is not None:
            if type(run_id) is not int or run_id <= 0:
                raise WorkflowUnavailable()
            save_retirement("WORKFLOW_SUBMITTED", workflow_run_id=run_id)
        raise JobDeferred("DEMO_WORKFLOW_PENDING", 15)
    if type(run_id) is not int or run_id <= 0:
        raise ValueError("Eindeutige GitHub-Workflow-Kennung erforderlich")
    run = workflow_request("GET", prefix + f"runs/{run_id}")
    if (
        not isinstance(run, dict)
        or type(run.get("id")) is not int
        or run["id"] != run_id
        or run.get("display_title") != "Retire demo " + payload["operation"]
    ):
        raise WorkflowUnavailable()
    if run.get("event") != "workflow_dispatch" or run.get("head_branch") != "main":
        raise WorkflowUnavailable()
    if run.get("status") != "completed":
        if cancel and state.get("stage") != "CANCEL_REQUESTED":
            workflow_request("POST", prefix + f"runs/{run_id}/cancel")
            save_retirement("CANCEL_REQUESTED")
        raise JobDeferred("DEMO_WORKFLOW_PENDING", 15)
    if run.get("conclusion") == "success":
        return True
    if cancel:
        return False
    failed = [*state.get("failed_runs", []), run_id]
    save_retirement("WORKFLOW_FAILED", workflow_run_id=None, dispatch_started_at=None, failed_runs=failed)
    raise WorkflowUnavailable()
