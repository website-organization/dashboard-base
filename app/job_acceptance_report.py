import json

from app.acceptance_report import acceptance_report
from app.job_acceptance_plan import job_acceptance_plan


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


def public_phases(records, current_findings=()):
    result = {}
    for key, phase in records.items():
        findings = phase.get("findings", []) or [entry for entry in current_findings if str(entry["phase"]) == key]
        actions = []
        for action in phase.get("actions", []):
            own = [entry for entry in findings if entry.get("action") == action["name"]]
            actions.append({**action, "reason": json.dumps(own, ensure_ascii=False) if own else None})
        result[key] = {**phase, "actions": actions, "findings": json.dumps(findings, ensure_ascii=False)}
    return result


def job_acceptance_report(build):
    if build is None or not any(key in (build.review or {}) for key in ("acceptance", "pipeline")):
        return None
    report = acceptance_report(build.review)
    pipeline = (build.review or {}).get("pipeline", {})
    return {
        "status": report["status"],
        "round": report["round"],
        "commit": build.commit_sha,
        "pipeline_status": pipeline.get("status", "RUNNING"),
        "blocked_reason": pipeline.get("blocked_reason"),
        "rounds": [
            {
                **entry,
                "phases": public_phases(entry["phases"], build.review.get("round_findings", []) if entry["number"] == pipeline.get("round") else []),
                "checks": public_checks(entry.get("checks", {})),
                "plan": job_acceptance_plan({"acceptance": {"plan": entry.get("plan")}}),
            }
            for entry in pipeline.get("rounds", [])
        ],
        "checks": public_checks(report["checks"]),
        "plan": job_acceptance_plan(build.review),
    }
