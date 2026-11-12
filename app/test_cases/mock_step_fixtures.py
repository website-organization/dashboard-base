from datetime import UTC, datetime

started = datetime(2026, 11, 12, 10, 0, tzinfo=UTC)
start_text = "2026-11-12T10:00:00+00:00"
end_text = "2026-11-12T10:00:01+00:00"


def phase_entry(stage="PREPARE", status="RUNNING", **values):
    terminal = status in {"PASSED", "FAILED", "CANCELLED"}
    return {
        "id": stage,
        "status": status,
        "started_at": start_text,
        "updated_at": end_text if terminal else start_text,
        "completed_at": end_text if terminal else None,
        "duration_ms": 1000 if terminal else None,
        "attempts": 1,
        "wait_reason": None,
        "error": None,
        "retry_count": 0,
        "last_error": None,
        "timing_error": None,
        **values,
    }
