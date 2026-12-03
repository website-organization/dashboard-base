def compact_report(report):
    if report is None:
        return None
    rounds = []
    for entry in report.get("rounds", []):
        phases = {
            key: {
                **{name: phase.get(name) for name in ("label", "status", "started_at", "finished_at")},
                "reused": bool(phase.get("reused")),
                "actions": [],
                "previous_windows": phase.get("previous_windows", []),
            }
            for key, phase in entry.get("phases", {}).items()
        }
        rounds.append({**{name: entry.get(name) for name in ("number", "started_at", "finished_at")}, "phases": phases})
    return {
        "status": report.get("status", "PENDING"),
        "round": report.get("round", 0),
        "pipeline_status": report.get("pipeline_status", "BLOCKED"),
        "blocked_reason": None,
        "commit": None,
        "checks": [],
        "plan": None,
        "rounds": rounds,
        "details_deleted": True,
    }


def compact_summary(summary):
    result = {name: summary.get(name) for name in ("round", "pipeline_status", "passed", "failed", "pending")}
    result.update(
        blocked_reason=None,
        checks=[],
        has_plan=False,
        rounds=[{name: entry.get(name) for name in ("number", "status", "started_at", "finished_at")} for entry in summary.get("rounds", [])],
        version=f"archived:details-deleted:{summary.get('round', 0)}",
    )
    return result
