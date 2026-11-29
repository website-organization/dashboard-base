from app.job_planning_activity import public_scope_activity
from app.planning_progress_files import read_planning_progress, saved_planning_state


def planning_inputs(build, review, number):
    current = number == review.get("pipeline", {}).get("round")
    state = review.get("rebuild_plan", {}) if current else saved_planning_state(build.id, number)
    tracking = read_planning_progress(build.id, number)
    source = review.get("source", {}).get("pages", []) if current else []
    return state, tracking, source


def planning_overview(state, tracking, source=()):
    if not state and not tracking:
        return None
    descriptors = dict(tracking.get("scopes", {}))
    total = tracking.get("total_pages", max(len(source), (state.get("total_scopes") or 1) - 1))
    for index in range(total):
        key = str(index)
        if key in descriptors:
            continue
        page = source[index] if index < len(source) else {}
        path = state.get("proposal_candidates", {}).get(key, {}).get("original_identity", {}).get("path")
        descriptors[key] = {
            "key": key,
            "label": page.get("title") or path or f"Seite {index + 1}",
            "path": path,
            "source_url": page.get("url"),
            "status": "PENDING",
            "model_calls": [],
        }
    descriptors.setdefault(
        "global",
        {
            "key": "global",
            "label": "Gesamtplan",
            "path": None,
            "source_url": None,
            "status": "PENDING",
            "model_calls": [],
            "waiting_for": [str(index) for index in range(total)],
        },
    )
    scopes = []
    for key, original in descriptors.items():
        tracked = public_scope_activity(original)
        saved = state.get("pages", {}).get(key, {})
        failed = state.get("failed_attempts", {}).get(key, {})
        waiting = next(
            (
                item["waiting_for_pages"]
                for item in state.get("pending_dependencies", [])
                if str(item["page_index"]) == key or item["page_index"] is None and key == "global"
            ),
            [],
        )
        tracked_status = tracked.get("status", "PENDING")
        status = (
            tracked_status if tracked_status != "PENDING" else "FAILED" if failed else "PLANNED" if saved.get("status") == "PLANNED" else "PENDING"
        )
        if waiting and status == "PENDING":
            status = "WAITING"
        dependencies = [str(index) for index in waiting] or tracked.get("waiting_for", [])
        dependencies = [item for item in dependencies if state.get("pages", {}).get(item, {}).get("status") != "PLANNED"]
        calls = tracked.get("model_calls", [])
        scopes.append(
            {
                "key": key,
                "label": tracked["label"],
                "path": tracked.get("path"),
                "source_url": tracked.get("source_url"),
                "status": status,
                "started_at": tracked.get("started_at"),
                "finished_at": tracked.get("finished_at"),
                "step": "Plan erstellt"
                if status == "PLANNED" and tracked_status == "PENDING"
                else tracked.get("step") or ("Wartet auf Teilpläne" if dependencies else "Offen"),
                "reused": bool(tracked.get("reused")),
                "positions": saved.get("positions"),
                "occurrences": saved.get("occurrences"),
                "blocker_count": saved.get("blockers", 0),
                "blockers": saved.get("first_blockers", []),
                "error": tracked.get("error") or (failed.get("validation_error") if status in {"FAILED", "BLOCKED"} else None),
                "waiting_for": [descriptors[item]["label"] for item in dependencies if item in descriptors],
                "model_calls": calls,
                "corrections": sum(call["kind"] == "CORRECTION" for call in calls),
                "plan_available": saved.get("status") == "PLANNED",
            }
        )
    scopes.sort(key=lambda scope: (scope["key"] == "global", int(scope["key"]) if scope["key"] != "global" else 0))
    return {
        "status": state.get("status", "PLANNING"),
        "total_pages": total,
        "planned_pages": sum(scope["status"] == "PLANNED" for scope in scopes if scope["key"] != "global"),
        "parallelism": tracking.get("parallelism"),
        "updated_at": tracking.get("updated_at"),
        "shared_files": tracking.get("shared_files", []),
        "notice": None
        if tracking
        else "Diese Planung begann vor der detaillierten Fortschrittsprotokollierung. Einzelne Laufzeiten und Modellaufrufe sind nicht überliefert.",
        "scopes": scopes,
    }


def job_rebuild_planning(build, review, number):
    return planning_overview(*planning_inputs(build, review, number))
