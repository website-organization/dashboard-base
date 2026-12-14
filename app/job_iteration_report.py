import json

from app.website_correction_schema import inspection_areas


def iteration_check_records(review, number):
    if review.get("pipeline", {}).get("policy") in {7, 8}:
        status = review["pipeline"].get("status", "RUNNING")
        return {
            "changes": {
                "id": "changes",
                "label": "Prüfung der Adminänderungen",
                "status": "FAILED" if status == "COMPLETED" else status,
                "expected": "Beauftragte Änderungen korrekt umgesetzt",
                "method": "Abgleich von Adminanweisung und Git-Diff; technische Werkzeugprüfung",
                "waiting_for": [],
                "reused": False,
                "checked_at": None,
                "evidence": "",
                "findings": [],
            }
        }
    if review.get("pipeline", {}).get("policy", 1) >= 5:
        return {}
    result = review.get("phase_results", {}).get(str(number), {}).get("4", {}).get("areas", {})
    iteration = next((entry for entry in review.get("pipeline", {}).get("rounds", []) if entry["number"] == number), {})
    actions = {entry["name"]: entry for entry in iteration.get("phases", {}).get("4", {}).get("actions", [])}
    records = {}
    for area, label in inspection_areas.items():
        value = result.get(area, {})
        action = actions.get("inspection:" + area, {})
        records[area] = {
            "id": area,
            "label": label,
            "status": value.get("status", action.get("status", "PENDING")),
            "expected": label + "; dokumentiertes Ergebnis ohne offene Befunde",
            "method": "Playwright-Stichprobe an der tatsächlichen Vorschau"
            if area == "implementation"
            else "Stichprobe der aktuellen Phasenergebnisse",
            "waiting_for": [],
            "reused": False,
            "checked_at": action.get("finished_at"),
            "evidence": value.get("evidence", ""),
            "findings": [
                {
                    "area": label,
                    "evidence": json.dumps(finding, ensure_ascii=False),
                    "expected": str(finding.get("expected") or finding.get("expected_result") or "Befund beheben"),
                }
                for finding in value.get("findings", [])
                if finding.get("status", "OPEN") == "OPEN"
            ],
        }
    return records


def iteration_report(review, number):
    records = iteration_check_records(review, number)
    if not records:
        return {"status": review.get("pipeline", {}).get("status", "PENDING"), "round": number, "checks": {}}
    statuses = {entry["status"] for entry in records.values()}
    status = "FAILED" if statuses.intersection({"FAILED", "BLOCKED"}) else "PASSED" if statuses == {"PASSED"} else "PENDING"
    return {"status": status, "round": number, "checks": records}
