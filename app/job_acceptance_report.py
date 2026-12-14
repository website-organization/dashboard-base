import json

from app.acceptance_report import acceptance_report
from app.job_acceptance_plan import job_acceptance_plan
from app.job_admin_change import public_admin_phase
from app.job_capture_progress import capture_progress
from app.job_inspection_pages import inspection_pages
from app.job_iteration_report import iteration_check_records, iteration_report
from app.job_media_preparation import public_media_preparation
from app.job_phase_pages import phase_pages
from app.job_phase_retry_allowed import phase_retry_allowed
from app.job_phase_rules import public_phase_rules
from app.job_rebuild_planning import job_rebuild_planning
from app.job_report_errors import JobRoundNotFound
from app.job_test_planning import job_test_planning
from app.job_view_selection_history import historical_selection
from app.job_website_planning import job_website_planning
from app.technical_cleanup_records import public_cleanup_phase
from app.website_inspection_status import public_inspection_phase
from app.website_pipeline_phases import phase_order


def public_checks(records):
    return [
        {
            **{key: entry[key] for key in ("id", "label", "status", "expected", "waiting_for", "findings", "reused")},
            "method": entry.get("method", "Im archivierten Prüfplan dokumentierte Methode"),
            "evidence": json.dumps(entry.get("evidence", {}), ensure_ascii=False),
            "checked_at": entry.get("checked_at"),
        }
        for entry in records.values()
    ]


def public_phases(records, current_findings=(), cleanup=None):
    result = {}
    for key, phase in records.items():
        if key == "7" and cleanup:
            phase = public_cleanup_phase(phase, cleanup)
        findings = phase.get("findings", []) or [entry for entry in current_findings if str(entry["phase"]) == key]
        actions = []
        for action in phase.get("actions", []):
            own = [entry for entry in findings if entry.get("action") == action["name"]]
            actions.append({**action, "reason": json.dumps(own, ensure_ascii=False) if own else action.get("reason")})
        result[key] = {**phase, "actions": actions, "findings": json.dumps(findings, ensure_ascii=False)}
    return result


def job_acceptance_report(
    build, review=None, round_number=None, current_only=False, compact=False, phase_index=None, capture_summary=False, capture_index=None
):
    review = (build.review or {}) if review is None and build else review or {}
    if build is None or not any(key in review for key in ("acceptance", "pipeline")):
        return None
    original_review = review
    independent = review.get("independent_website", False)
    pipeline = review.get("pipeline", {})
    admin_change = pipeline.get("policy") in {7, 8}
    single_run = independent and pipeline.get("policy", 1) >= 5
    retryable = phase_retry_allowed(build, review)
    rounds = pipeline.get("rounds", [])
    if single_run:
        rounds = [entry for entry in rounds if entry["number"] == pipeline.get("round")]
    inspection = [] if independent else inspection_pages(review)
    if round_number is not None:
        rounds = [entry for entry in rounds if entry["number"] == round_number]
        if not rounds:
            raise JobRoundNotFound("Prüfschleife fehlt")
        selected = rounds[0]
        if selected["number"] != pipeline.get("round"):
            inspection = selected.get("inspection_pages", [])
            review = {"acceptance": {"checks": selected.get("checks", {}), "plan": selected.get("plan"), "round": selected["number"]}}
    elif current_only:
        rounds = []
    saved = review.get("acceptance") or {}
    report = (
        iteration_report(original_review, round_number or pipeline.get("round", 1))
        if independent
        else acceptance_report({**review, "acceptance": {"policy": 1, "checks": {}, "round": 0, **saved, "history": []}})
    )
    return {
        "inspection_pages": inspection,
        "status": report["status"],
        "round": report["round"],
        "commit": build.commit_sha if round_number is None else None,
        "pipeline_status": pipeline.get("status", "RUNNING"),
        "single_run": single_run,
        "blocked_reason": pipeline.get("blocked_reason"),
        "rounds": [
            {
                **entry,
                "capture_progress": capture_progress(build, original_review, entry["number"])
                if not admin_change and not compact and phase_index in {None, 0}
                else None,
                "website_planning": job_website_planning(build, original_review, entry["number"], phase_index)
                if not admin_change and not compact and phase_index in {None, 1, 5, 6}
                else {},
                "work_pages": {
                    str(index): phase_pages(build, original_review, entry["number"], index, capture_summary, capture_index)
                    for index in (0, 2)
                    if not admin_change and not compact and phase_index in {None, index}
                },
                "inspection_pages": inspection if entry["number"] == pipeline.get("round") else entry.get("inspection_pages", []),
                "phases": {
                    key: {
                        **(
                            public_inspection_phase(historical_selection(value, original_review, entry["number"]), original_review, entry["number"])
                            if key == "4"
                            else value
                        ),
                        "agent_instructions": public_phase_rules(build, int(key)) if not compact else None,
                        "admin_change": (public_admin_phase(build, original_review, int(key)) if not compact else {}) if admin_change else None,
                        "media_preparation": public_media_preparation(build, original_review) if key == "9" and not compact else [],
                        "can_retry": bool(
                            retryable
                            and value.get("started_at")
                            and original_review.get("lead_git", {}).get("before", {}).get(f"{entry['number']}:{key}")
                        ),
                    }
                    for key, value in public_phases(
                        {
                            key: value
                            for key, value in entry["phases"].items()
                            if int(key) in phase_order(pipeline) and (phase_index is None or key == str(phase_index))
                        },
                        review.get("round_findings", []) if entry["number"] == pipeline.get("round") else [],
                        original_review.get("technical_cleanup")
                        if entry["number"] == pipeline.get("round") == original_review.get("technical_cleanup", {}).get("outer_round")
                        else None,
                    ).items()
                    if not single_run or key != "8"
                },
                "planning": job_rebuild_planning(build, original_review, entry["number"])
                if not admin_change and not compact and phase_index in {None, 1}
                else None,
                "test_planning": None if independent else job_test_planning(build, original_review, entry["number"]),
                "checks": public_checks(iteration_check_records(original_review, entry["number"]) if independent else entry.get("checks", {})),
                "plan": job_acceptance_plan({"acceptance": {"plan": entry.get("plan")}}),
            }
            for entry in rounds
        ],
        "checks": public_checks(report["checks"]),
        "plan": None if independent else job_acceptance_plan(review),
    }
