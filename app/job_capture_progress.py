from app.job_phase_page_state import phase_page_state


def capture_progress(build, review, number):
    state, _ = phase_page_state(build, review, number, 0)
    goals = state.get("source_page_goals", {})
    if not goals:
        return None
    return {"discovered_urls": len(goals), "waiting_urls": sum(goal.get("status") == "WAITING" for goal in goals.values())}
