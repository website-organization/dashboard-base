from copy import deepcopy
from datetime import UTC, datetime

from app.agent_errors import CodexExecutionError, CodexOutputLimit, CodexTimeout
from app.media_process import MediaUnavailable
from app.runner_commands import RunnerCommandError
from app.source_errors import SourceUnavailable
from app.source_preservation import SourceFunctionUnavailable
from app.website_validation import SiteValidationError

round_failures = (
    RunnerCommandError,
    SourceFunctionUnavailable,
    SourceUnavailable,
    MediaUnavailable,
    CodexExecutionError,
    CodexOutputLimit,
    CodexTimeout,
    ValueError,
    KeyError,
    TypeError,
    OSError,
)


def record_round_finding(progress, phase, action, error):
    feedback = (
        error.feedback
        if isinstance(error, SiteValidationError)
        else {
            "step": action,
            "issues": [{"path": "Website", "code": action + "-failed", "message": str(error)[:4000]}],
        }
    )
    entry = {"phase": phase, "action": action, "feedback": feedback}
    findings = [known for known in progress.state.get("round_findings", []) if known != entry] + [entry]
    progress.save("PIPELINE_FINDINGS", round_findings=findings)
    return feedback


def run_round_action(progress, phase, name, action):
    try:
        return action()
    except round_failures as error:
        record_round_finding(progress, phase, name, error)
        return None


def finish_pipeline_phase(progress, phase, reason=None):
    pipeline = deepcopy(progress.state["pipeline"])
    record = pipeline["rounds"][-1]["phases"][str(phase)]
    findings = [entry for entry in progress.state.get("round_findings", []) if entry["phase"] == phase]
    record.update(status="BLOCKED" if reason else "FAILED" if findings else "PASSED", finished_at=datetime.now(UTC).isoformat())
    record.update(findings=findings, reason=reason)
    progress.save("PIPELINE_PHASE_COMPLETED", pipeline=pipeline)
