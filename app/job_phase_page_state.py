from app.build_artifact_layout import build_artifact_directory
from app.function_reuse_history import snapshot_field
from app.website_project_results import project_phases


def phase_page_state(build, review, number, index):
    pipeline = review.get("pipeline", {})
    record = next((entry for entry in pipeline.get("rounds", []) if entry["number"] == number), {})
    phase = record.get("phases", {}).get(str(index), {})
    if number == pipeline.get("round") and index == pipeline.get("phase"):
        return review, phase
    if review.get("independent_website"):
        state = {}
        results = review.get("phase_results", {}).get(str(number), {})
        for logical in project_phases:
            if project_phases[logical] > project_phases[index]:
                break
            data = results.get(str(logical), {}).get("data", {})
            values = data.get("state", {})
            stages = {**state.get("website_planning", {}), **values.get("website_planning", {})}
            state.update(values)
            if stages:
                state["website_planning"] = stages
        return state, phase
    fields = {
        "source",
        "original_audit",
        "response",
        "media_plan",
        "generation_failed_pages",
        "generated_page_ownership",
        "generation_next_page",
        "feedback",
        "rebuild_plan",
    }
    state = {}
    root = build_artifact_directory(build.id, create=False)
    for name in fields:
        try:
            state[name] = snapshot_field(root, f"schleife_{number}/phase_{index + 1}/ergebnis.json", name)
        except (FileNotFoundError, KeyError, ValueError, OSError):
            continue
    if not state.get("source"):
        try:
            state["source"] = snapshot_field(root, f"schleife_{number}/phase_1/ergebnis.json", "source")
        except (FileNotFoundError, KeyError, ValueError, OSError):
            if number == pipeline.get("round"):
                state["source"] = review.get("source", {})
    if not phase.get("started_at"):
        for name in ("response", "media_plan", "generation_failed_pages"):
            state.pop(name, None)
    return state, phase
