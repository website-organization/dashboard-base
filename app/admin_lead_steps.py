from app.admin_lead_labels import lead_checks


def validate_lead_steps(value):
    if "steps" not in value:
        return
    steps = value["steps"]
    if not isinstance(steps, list) or len(steps) > len(lead_checks):
        raise ValueError("Begrenzte tatsächliche Browserschritte erforderlich")
    total, passed = 0, []
    for index, step in enumerate(steps):
        if not isinstance(step, dict) or set(step) != {"id", "status", "duration_ms"}:
            raise ValueError("Vollständige Browserschrittmessung erforderlich")
        if step["id"] != list(lead_checks)[index] or not isinstance(step["status"], str) or step["status"] not in {"PASSED", "FAILED"}:
            raise ValueError("Browserschritte entsprechen nicht dem tatsächlichen Ablauf")
        if step["status"] == "FAILED" and index != len(steps) - 1:
            raise ValueError("Nach fehlgeschlagenem Browserschritt darf kein weiterer ausgeführt sein")
        duration = step["duration_ms"]
        if type(duration) is not int or not 0 <= duration <= 300_000:
            raise ValueError("Ungültige tatsächliche Browserschrittdauer")
        total += duration
        if step["status"] == "PASSED":
            passed.append(step["id"])
    if total > 300_000 or passed != value["checks"] or value["status"] == "PASSED" and len(passed) != len(lead_checks):
        raise ValueError("Browserschrittmessung widerspricht dem Prüfergebnis")


def lead_result_checks(proof):
    measured = {step["id"]: step for step in (proof or {}).get("steps", [])}
    passed = (proof or {}).get("checks", [])
    return [
        {
            "id": identifier,
            "name": name,
            "status": measured[identifier]["status"] if identifier in measured else "PASSED" if identifier in passed else "SKIPPED",
            "duration_ms": measured.get(identifier, {}).get("duration_ms"),
            "message": None if identifier in measured or identifier in passed else "Nicht ausgeführt; kein erfolgreicher Nachweis.",
        }
        for identifier, name in lead_checks.items()
    ]
