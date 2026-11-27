from app.acceptance_report import acceptance_report, correction_feedback, finish_check
from app.pipeline_round_actions import finish_pipeline_phase, record_round_finding
from app.website_validation import SiteValidationError


def review_failed_round(progress, workspace, repository, feedback):
    round_number = progress.state["pipeline"]["round"]
    if progress.state.get("failed_round_reviewed") == round_number:
        return feedback
    if progress.state["pipeline"]["phase"] < 3:
        from app.acceptance_release_plan import prepare_release_plan
        from app.acceptance_static import check_built_sources

        prepare_release_plan(progress, repository, workspace)
        check_built_sources(progress, workspace, repository)
    record_round_finding(progress, 4, feedback.get("step", "execution"), SiteValidationError(feedback))
    report = acceptance_report(progress.state)
    reason = "Kein ausführbares versionsgebundenes Artefakt: " + str(feedback.get("step", "execution"))
    for name in ("publication", "reachability", "preview_protection", "browser", "media_quality"):
        if report["checks"][name]["status"] in {"PENDING", "RUNNING"}:
            evidence = {"execution": "NOT_EXECUTED", "reason": reason}
            report = finish_check(
                report,
                name,
                "BLOCKED",
                evidence,
                {
                    "step": name,
                    "issues": [
                        {"path": "Website", "code": "check-not-executable", "check": name, "message": reason},
                    ],
                },
            )
    progress.save("ROUND_CHECKS_COMPLETED", acceptance=report, failed_round_reviewed=round_number)
    finish_pipeline_phase(progress, 4)
    combined = correction_feedback(progress.state)
    issues = [*feedback.get("issues", []), *combined["issues"]]
    issues.extend(issue for entry in progress.state.get("round_findings", []) for issue in entry["feedback"].get("issues", []))
    return {**combined, "issues": issues}


def retry_round_state():
    return {"generation_repair_round": 0, "repair_round": 0, "generation_feedback": None, "round_actions_started": None}
