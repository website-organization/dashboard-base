from app.mock_step_plan import step_mode, step_names
from app.mock_step_values import checked_step_entries, measured_report


def recorded_steps(report, stages, key="step_evidence"):
    measured = measured_report(report)
    try:
        entries = checked_step_entries(report.get(key, [])) if measured else []
        if any(entry["id"] not in stages for entry in entries):
            raise ValueError("Gespeicherter Schritt gehört nicht zu diesem Testabschnitt")
    except ValueError:
        entries, measured = [], False
    found = {entry["id"]: entry for entry in entries}
    return [
        {
            "id": stage,
            "name": step_names[stage],
            "mode": step_mode(stage),
            "status": "NOT_RUN" if measured else "NOT_RECORDED",
            "started_at": None,
            "updated_at": None,
            "completed_at": None,
            "duration_ms": None,
            "attempts": 0,
            "wait_reason": None,
            "error": None,
            "retry_count": 0,
            "last_error": None,
            "timing_error": None,
            **found.get(stage, {}),
        }
        for stage in stages
    ]


def recorded_cleanup(report):
    return recorded_steps(report, ["CLEANUP"], "cleanup_step")[0] if measured_report(report) else None
