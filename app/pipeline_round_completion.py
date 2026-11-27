from app.acceptance_report import acceptance_report, correction_feedback, finish_check
from app.job_action_required import JobActionRequired
from app.pipeline_round_actions import finish_pipeline_phase
from app.website_pipeline_unavailable import blocked_pipeline


def finish_unavailable_checks(progress, names, reason):
    report = acceptance_report(progress.state)
    changed = False
    for name in names:
        entry = report["checks"][name]
        if entry["status"] not in {"PENDING", "RUNNING"}:
            continue
        dependencies = [key for key in entry["dependencies"] if report["checks"][key]["status"] != "PASSED"]
        detail = "Voraussetzungen nicht bestanden: " + ", ".join(dependencies) if dependencies else str(reason)
        detail = name + ": " + detail
        evidence = {**entry.get("evidence", {}), "execution": "PARTIAL" if entry["status"] == "RUNNING" else "NOT_EXECUTED"}
        evidence.update(reason=detail, dependencies=dependencies, previous_status=entry["status"])
        issue = {"path": "Website", "code": "check-not-executable", "check": name, "message": detail}
        report = finish_check(report, name, "BLOCKED", evidence, {"step": name, "issues": [issue]})
        changed = True
    if changed:
        progress.save("ROUND_CHECKS_COMPLETED", acceptance=report)


def completed_round_feedback(progress):
    feedback = correction_feedback(progress.state)
    unresolved = [entry for entry in progress.state.get("round_findings", []) if not entry.get("resolved_by")]
    feedback["issues"].extend(issue for entry in unresolved for issue in entry["feedback"].get("issues", []))
    finish_pipeline_phase(progress, 4)
    external = [entry for entry in unresolved if entry.get("external")]
    if external:
        reason = "; ".join(issue.get("message", issue["code"]) for entry in external for issue in entry["feedback"].get("issues", []))
        pipeline = blocked_pipeline(progress.state, JobActionRequired(reason))
        progress.save("ACCEPTANCE_BLOCKED", pipeline=pipeline)
        raise JobActionRequired(reason)
    return feedback
