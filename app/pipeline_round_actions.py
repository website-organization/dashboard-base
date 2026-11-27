from copy import deepcopy
from datetime import UTC, datetime

from app.pipeline_failure_types import external_failure, round_failures
from app.source_errors import SourceUnavailable
from app.source_function_inventory import inventory_digest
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
        "external": external_failure(error)
        or any(issue.get("external") for issue in feedback.get("issues", []))
        or (
            phase == 0
            and action == "source_capture"
            and isinstance(error, SourceUnavailable)
            and sum(
                all(issue in previous.get("findings", {}).get("issues", []) for issue in feedback.get("issues", []))
                for previous in progress.state.get("pipeline", {}).get("rounds", [])[:-1]
            )
            >= 2
        ),
    }
    findings = [known for known in progress.state.get("round_findings", []) if known != entry] + [entry]
    progress.save("PIPELINE_FINDINGS", round_findings=findings)
    return feedback


def run_round_action(progress, phase, name, action):
    try:
        result = action()
        findings = [entry for entry in progress.state.get("round_findings", []) if entry["phase"] != phase or entry["action"] != name]
        if findings != progress.state.get("round_findings", []):
            progress.save("PIPELINE_FINDINGS", round_findings=findings)
        return result
    except round_failures as error:
        record_round_finding(progress, phase, name, error)
        return None


def finish_pipeline_phase(progress, phase, reason=None):
    pipeline = deepcopy(progress.state["pipeline"])
    record = pipeline["rounds"][-1]["phases"][str(phase)]
    findings = [entry for entry in progress.state.get("round_findings", []) if entry["phase"] == phase]
    record.update(status="BLOCKED" if reason else "FAILED" if findings else "PASSED", finished_at=datetime.now(UTC).isoformat())
    report = progress.state.get("acceptance", {})
    if phase == 3 and report.get("checks", {}).get("test_plan", {}).get("status") != "PASSED":
        record["status"] = "FAILED"
    if phase == 4 and any(entry["status"] != "PASSED" for entry in report.get("checks", {}).values()):
        record["status"] = "FAILED"
    fields = {
        0: ("source", "original_snapshot", "original_audit", "original_image_information", "update_reference_views"),
        1: ("rebuild_plan", "update_plan"),
        2: ("response", "media_plan", "media_library"),
        3: ("function_planning",),
        4: ("acceptance",),
    }
    identity = inventory_digest({key: progress.state.get(key) for key in fields[phase]})
    prior = pipeline["rounds"][-2]["phases"].get(str(phase), {}) if len(pipeline["rounds"]) > 1 else {}
    record.update(findings=findings, reason=reason, identity=identity, reused=not findings and identity == prior.get("identity"))
    progress.save("PIPELINE_PHASE_COMPLETED", pipeline=pipeline)
