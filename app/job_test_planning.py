import json

from app.build_artifact_files import read_artifact_file
from app.job_planning_activity import public_scope_activity
from app.planning_progress_files import planning_directory, read_planning_progress


def test_planning_inputs(build, review, number):
    if number == review.get("pipeline", {}).get("round"):
        return review.get("function_planning", {}), review.get("source", {}).get("pages", [])
    try:
        directory = planning_directory(build.id, number, phase=4)
        manifest = json.loads(read_artifact_file(directory.parent.parent / "manifest.json"))
        if manifest.get("build_id") != build.id:
            return {}, []
        state = json.loads(read_artifact_file(directory / "ergebnis.json"))
        return state.get("function_planning", {}), []
    except FileNotFoundError:
        return {}, []


def job_test_planning(build, review, number):
    state, originals = test_planning_inputs(build, review, number)
    tracking = read_planning_progress(build.id, number, 4)
    if not state and not tracking:
        return None
    plans, blocked = state.get("pages", {}), state.get("blocked_pages", {})
    descriptors = tracking.get("scopes", {})
    indices = set(descriptors) | set(plans) | set(blocked) | {str(index) for index in range(len(originals))}
    scopes = []
    for key in sorted(indices, key=int):
        original = originals[int(key)] if int(key) < len(originals) else {}
        plan = plans.get(key, {})
        tracked = public_scope_activity(descriptors.get(key, {}))
        feedback = blocked.get(key, {})
        status = tracked.get("status", "PENDING")
        if status == "PENDING":
            status = "FAILED" if feedback else "PLANNED" if key in plans else "PENDING"
        messages = [issue.get("message", issue.get("code", "Befund")) for issue in feedback.get("issues", [])]
        scopes.append(
            {
                "key": key,
                "label": tracked.get("label") or original.get("title") or f"Seite {int(key) + 1}",
                "path": tracked.get("path") or next((case["path"] for case in plan.get("cases", [])), None),
                "source_url": tracked.get("source_url") or original.get("url"),
                "status": status,
                "started_at": tracked.get("started_at"),
                "finished_at": tracked.get("finished_at"),
                "step": tracked.get("step") or ("Prüfplan gespeichert" if key in plans else "Noch nicht protokolliert"),
                "reused": bool(tracked.get("reused")),
                "positions": tracked.get("positions", len(plan.get("capabilities", []))),
                "occurrences": len(plan.get("cases", [])) if key in plans else None,
                "blocker_count": len(messages),
                "blockers": [
                    {"subject": "Prüfplanung", "reason": message, "next_action": "Befund im nächsten Planungsschritt beheben"}
                    for message in messages[:3]
                ],
                "error": tracked.get("error") or ("; ".join(messages) if messages else None),
                "waiting_for": [],
                "model_calls": tracked.get("model_calls", []),
                "corrections": sum(call["kind"] == "CORRECTION" for call in tracked.get("model_calls", [])),
                "plan_available": key in plans,
            }
        )
    return {
        "total_pages": len(indices),
        "planned_pages": len(plans),
        "scopes": scopes,
        "notice": None if tracking else "Einzelne Laufzeiten und Modellaufrufe wurden für diese Prüfplanung bisher nicht protokolliert.",
    }


def test_scope_content(build, review, number, key):
    plan = test_planning_inputs(build, review, number)[0].get("pages", {}).get(key)
    return json.dumps(plan, ensure_ascii=False, indent=2) if plan is not None else None
