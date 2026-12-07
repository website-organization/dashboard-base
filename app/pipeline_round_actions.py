from copy import deepcopy
from datetime import UTC, datetime

from app.pipeline_failure_types import external_failure, round_failures
from app.source_function_inventory import inventory_digest
from app.website_inspection_status import inspection_execution_status
from app.website_planning_findings import blocks_planning_phase
from app.website_validation import SiteValidationError


def record_round_finding(progress, phase, action, error):
    feedback = (
        error.feedback
        if isinstance(error, SiteValidationError)
        else {
            "step": action,
            "issues": [{"path": "Website", "code": action + "-failed", "message": str(error)[:4000]}],
        }
    )
    entry = {
        "phase": phase,
        "action": action,
        "feedback": feedback,
        "external": external_failure(error) or any(issue.get("external") for issue in feedback.get("issues", [])),
    }
    findings = [known for known in progress.state.get("round_findings", []) if known != entry] + [entry]
    progress.save("PIPELINE_FINDINGS", round_findings=findings)
    return feedback


def run_round_action(progress, phase, name, action):
    record_round_action(progress, phase, name, "RUNNING")
    try:
        result = action()
        findings = [entry for entry in progress.state.get("round_findings", []) if entry["phase"] != phase or entry["action"] != name]
        if findings != progress.state.get("round_findings", []):
            progress.save("PIPELINE_FINDINGS", round_findings=findings)
        record_round_action(progress, phase, name, "COMPLETED")
        return result
    except round_failures as error:
        if name in {"website_design", "website_mapping", "website_page_plans"}:
            from app.website_planning_state import fail_planning_stage

            stage_name = {"website_design": "DESIGN", "website_mapping": "MAPPING", "website_page_plans": "PAGE_PLANS"}[name]
            fail_planning_stage(progress, stage_name, error)
        record_round_finding(progress, phase, name, error)
        record_round_action(progress, phase, name, "FAILED")
        return None


def record_round_action(progress, phase, name, status, reused=False, *, reason=None, checkpoint=None):
    pipeline = deepcopy(progress.state["pipeline"])
    record = pipeline["rounds"][-1]["phases"][str(phase)]
    actions = [entry for entry in record.get("actions", []) if entry["name"] != name]
    prior = next((entry for entry in record.get("actions", []) if entry["name"] == name), {})
    reused = reused or status == "COMPLETED" and prior.get("status") == "REUSED"
    now = datetime.now(UTC).isoformat()
    entry = {
        "name": name,
        "status": status,
        "reused": reused,
        "started_at": prior.get("started_at") or now,
        "finished_at": None if status == "RUNNING" else now,
    }
    if reason is not None:
        entry["reason"] = reason
    record["actions"] = [*actions, entry]
    progress.save("PIPELINE_ACTION", pipeline=pipeline, **(checkpoint or {}))


def finish_pipeline_phase(progress, phase, reason=None):
    pipeline = deepcopy(progress.state["pipeline"])
    record = pipeline["rounds"][-1]["phases"][str(phase)]
    findings = [entry for entry in progress.state.get("round_findings", []) if entry["phase"] == phase and not entry.get("resolved_by")]
    blocking = [entry for entry in findings if any(blocks_planning_phase(issue, phase) for issue in entry["feedback"].get("issues", []))]
    record.update(status="BLOCKED" if reason else "FAILED" if blocking else "PASSED", finished_at=datetime.now(UTC).isoformat())
    report = progress.state.get("acceptance", {})
    if phase == 3 and report.get("checks", {}).get("test_plan", {}).get("status") != "PASSED":
        record["status"] = "FAILED"
    if phase == 4 and any(entry["status"] != "PASSED" for entry in report.get("checks", {}).values()):
        record["status"] = "FAILED"
    if phase == 4 and progress.state.get("independent_website"):
        areas = progress.state.get("phase_results", {}).get(str(pipeline["round"]), {}).get("4", {}).get("areas", {})
        record["status"] = inspection_execution_status(areas)
    elif progress.state.get("independent_website"):
        result = progress.state.get("phase_results", {}).get(str(pipeline["round"]), {}).get(str(phase), {})
        if any(blocks_planning_phase(finding, phase) for finding in result.get("findings", [])):
            record["status"] = "FAILED"
    if pipeline.get("policy") in {7, 8}:
        result = progress.state.get("phase_results", {}).get("1", {}).get(str(phase), {}).get("data", {})
        record["status"] = "FAILED" if any(action["status"] == "FAILED" for action in record.get("actions", [])) else "PASSED"
        if phase == 4:
            record["status"] = result.get("execution_status", "FAILED")
    fields = {
        0: ("source", "original_snapshot", "original_audit", "original_image_information", "update_reference_views"),
        1: ("rebuild_plan", "update_plan"),
        2: ("response", "media_plan", "media_library"),
        3: ("function_planning",),
        4: ("acceptance",),
        5: ("website_planning",),
        6: ("website_planning",),
        7: ("technical_cleanup",),
        8: ("correction_plan",),
        9: ("media_preparation", "prepared_media_bindings", "media_library"),
    }
    identity = inventory_digest({key: progress.state.get(key) for key in fields[phase]})
    actions = record.get("actions", [])
    record.update(findings=findings, reason=reason, identity=identity, reused=bool(actions) and all(item["reused"] for item in actions))
    if pipeline.get("policy") in {7, 8} and record["status"] == "FAILED" and not reason:
        record["reason"] = next((item.get("reason") for item in reversed(actions) if item["status"] == "FAILED"), None)
    progress.save("PIPELINE_PHASE_COMPLETED", pipeline=pipeline)
