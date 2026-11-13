from sqlalchemy import select

from app.database import database
from app.mock_browser_proof import browser_proof
from app.models import PortalRequest, WebsiteBuild


def recovered_browser_failure(case, task):
    recovery = next((entry for entry in case.report.get("recovered_updates", []) if entry.get("failure", {}).get("task_id") == task.id), None)
    if recovery is None or task.status != "FAILED" or task.operation != "review":
        return False
    failure = recovery["failure"]
    build = database.session.get(WebsiteBuild, recovery["build_id"])
    proof = task.proof or {}
    try:
        browser_proof(proof, task, case.run_id)
    except (ValueError, TypeError):
        return False
    if (
        build is None
        or build.customer_id != case.customer_id
        or build.update_request_id != recovery["update_request_id"]
        or (build.review or {}).get("recovery") != {key: value for key, value in recovery.items() if key not in {"build_id", "update_request_id"}}
        or recovery.get("state") != "RESTORED"
        or failure != {"task_id": task.id, "version": task.version, "error": proof.get("error")}
        or proof.get("error") not in {"TEXT_CLIPPED", "LAYOUT_OVERFLOW"}
        or proof.get("id") != task.id
        or task.version.split(":")[0] != str(build.id)
        or recovery["publication"]["commit"] == recovery["rejected_commit"]
        or recovery["publication"]["source_tree"] == recovery["rejected_tree"]
    ):
        return False
    parent = database.session.scalar(select(PortalRequest.id).where(PortalRequest.update_request_id == build.update_request_id))
    for _ in range(8):
        reply = database.session.scalar(
            select(PortalRequest).where(PortalRequest.customer_id == case.customer_id, PortalRequest.reply_to_id == parent)
        )
        if reply is None:
            return False
        completed = database.session.scalar(
            select(WebsiteBuild.id).where(
                WebsiteBuild.update_request_id == reply.update_request_id,
                WebsiteBuild.customer_id == case.customer_id,
                WebsiteBuild.status == "PUSHED",
            )
        )
        if completed in case.report.get("completed_update_builds", []):
            return True
        parent = reply.id
    return False
