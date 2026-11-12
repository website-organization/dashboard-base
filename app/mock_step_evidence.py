from app.mock_step_plan import active_step_statuses, step_names, terminal_step_statuses
from app.mock_step_values import checked_step_entries, step_datetime, step_duration


def start_step(entries, stage, now):
    copied = checked_step_entries(entries)
    timestamp = step_datetime(now.isoformat()).isoformat()
    if not isinstance(stage, str) or stage not in step_names:
        raise ValueError("Bekannter tatsächlicher Testschritt erforderlich")
    if any(entry["id"] != stage and entry["status"] in active_step_statuses for entry in copied):
        raise ValueError("Eindeutiger aktueller Testschritt erforderlich")
    entry = next((entry for entry in copied if entry["id"] == stage), None)
    if entry:
        if entry["status"] in terminal_step_statuses:
            raise ValueError("Bereits beendeter Testschritt darf nicht erneut ausgeführt werden")
        entry.update(status="RUNNING", attempts=entry["attempts"] + 1, updated_at=timestamp, wait_reason=None, error=None)
    else:
        copied.append(
            {
                "id": stage,
                "status": "RUNNING",
                "started_at": timestamp,
                "updated_at": timestamp,
                "completed_at": None,
                "duration_ms": None,
                "attempts": 1,
                "wait_reason": None,
                "error": None,
                "retry_count": 0,
                "last_error": None,
                "timing_error": None,
            }
        )
    return checked_step_entries(copied)


def finish_step(entries, stage, status, now, error=None):
    copied = checked_step_entries(entries)
    if not isinstance(stage, str) or stage not in step_names or not isinstance(status, str) or status not in terminal_step_statuses:
        raise ValueError("Terminaler tatsächlicher Schrittstatus erforderlich")
    entry = next((entry for entry in copied if entry["id"] == stage), None)
    if entry is None or entry["status"] in terminal_step_statuses:
        return copied
    duration = step_duration(step_datetime(entry["started_at"]), step_datetime(now.isoformat()))
    entry.update(
        status=status,
        completed_at=now.isoformat(),
        updated_at=now.isoformat(),
        duration_ms=duration,
        wait_reason=None,
        error=error,
        timing_error="CLOCK_MOVED_BACKWARDS" if duration is None else None,
    )
    return checked_step_entries(copied)


def wait_step(entries, stage, reason, now, error=None):
    copied = checked_step_entries(entries)
    if not isinstance(stage, str) or stage not in step_names:
        raise ValueError("Bekannter tatsächlicher Testschritt erforderlich")
    entry = next((entry for entry in copied if entry["id"] == stage), None)
    if entry is None or entry["status"] in terminal_step_statuses:
        return copied
    entry.update(status="RETRYING" if error else "WAITING", updated_at=now.isoformat(), wait_reason=reason, error=error)
    if error:
        entry.update(retry_count=entry["retry_count"] + 1, last_error=error)
    return checked_step_entries(copied)


def queue_step(entries, stage, now):
    copied = checked_step_entries(entries)
    if any(entry["id"] == stage for entry in copied):
        return copied
    copied = start_step(copied, stage, now)
    copied[-1].update(status="WAITING", attempts=0, wait_reason="MOCK_PHASE_EXECUTION_PENDING")
    return checked_step_entries(copied)
