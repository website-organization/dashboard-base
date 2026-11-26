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
                "checks": public_checks(entry.get("checks", {})),
                "plan": job_acceptance_plan({"acceptance": {"plan": entry.get("plan")}}),
            }
            for entry in pipeline.get("rounds", [])
        ],
        "checks": public_checks(report["checks"]),
        "plan": job_acceptance_plan(build.review),
    }
