from datetime import datetime, timedelta

from app.mock_step_plan import active_step_statuses, step_names, terminal_step_statuses

step_fields = {
    "id",
    "status",
    "started_at",
    "updated_at",
    "completed_at",
    "duration_ms",
    "attempts",
    "wait_reason",
    "error",
    "retry_count",
    "last_error",
    "timing_error",
}


def measured_report(report):
    return isinstance(report, dict) and type(report.get("step_evidence_version")) is int and report["step_evidence_version"] == 1


def step_datetime(value):
    if not isinstance(value, str):
        raise ValueError("Gespeicherter tatsächlicher Schrittzeitpunkt erforderlich")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("Gültiger Schrittzeitpunkt erforderlich") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Schrittzeitpunkt mit Zeitzone erforderlich")
    return parsed


def step_duration(started, completed):
    delta = completed - started
    return delta // timedelta(milliseconds=1) if delta >= timedelta() else None


def checked_step_entries(entries):
    if not isinstance(entries, list) or len(entries) > len(step_names):
        raise ValueError("Begrenzte gespeicherte Schrittliste erforderlich")
    copied, found = [], set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != step_fields:
            raise ValueError("Vollständiger gespeicherter Schrittnachweis erforderlich")
        stage, status = entry["id"], entry["status"]
        if not isinstance(stage, str) or stage not in step_names or stage in found:
            raise ValueError("Eindeutiger bekannter Testschritt erforderlich")
        if not isinstance(status, str) or status not in active_step_statuses | terminal_step_statuses:
            raise ValueError("Bekannter tatsächlicher Schrittstatus erforderlich")
        found.add(stage)
        started = step_datetime(entry["started_at"])
        step_datetime(entry["updated_at"])
        if type(entry["attempts"]) is not int or entry["attempts"] < 0 or type(entry["retry_count"]) is not int or entry["retry_count"] < 0:
            raise ValueError("Tatsächliche ganzzahlige Schrittversuche erforderlich")
        for name in ["wait_reason", "error", "last_error"]:
            value = entry[name]
            if value is not None and (not isinstance(value, str) or not 0 < len(value) <= 80 or not value.isidentifier()):
                raise ValueError("Begrenzter technischer Schrittgrund erforderlich")
        pending = status == "WAITING" and entry["wait_reason"] == "MOCK_PHASE_EXECUTION_PENDING" and entry["error"] is None
        stopped = status in {"FAILED", "CANCELLED"} and entry["error"] is not None
        if entry["attempts"] == 0 and (not (pending or stopped) or entry["retry_count"] or entry["last_error"] is not None):
            raise ValueError("Nicht ausgeführte Phase darf nur nachvollziehbar warten oder beendet sein")
        if status in terminal_step_statuses:
            duration = step_duration(started, step_datetime(entry["completed_at"]))
            if duration is not None and (type(entry["duration_ms"]) is not int or entry["duration_ms"] != duration):
                raise ValueError("Schrittdauer stimmt nicht mit den aufgezeichneten Zeitpunkten überein")
            expected_error = "CLOCK_MOVED_BACKWARDS" if duration is None else None
            if (duration is None and entry["duration_ms"] is not None) or entry["timing_error"] != expected_error:
                raise ValueError("Unbekannte Schrittdauer darf nicht erfunden werden")
        elif any(entry[name] is not None for name in ["completed_at", "duration_ms", "timing_error"]):
            raise ValueError("Laufender Schritt besitzt keinen fertigen Zeitnachweis")
        copied.append(dict(entry))
    if sum(entry["status"] in active_step_statuses for entry in copied) > 1:
        raise ValueError("Nur ein eigener Testschritt darf gleichzeitig aktiv sein")
    return copied
