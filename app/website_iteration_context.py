import json
from copy import deepcopy

from app.pipeline_round_actions import record_round_action
from app.website_phase_model_data import phase_model_data
from app.website_project_results import project_phases


def iteration_phase_results(state):
    number = str(state["pipeline"]["round"])
    return deepcopy(state.get("phase_results", {}).get(number, {}))


def iteration_instructions(state, phase):
    number = state["pipeline"]["round"]
    if number == 1 or state["pipeline"].get("policy", 1) >= 5:
        return []
    correction = state.get("round_instructions") or state.get("correction_plan", {})
    if correction.get("for_round") != number:
        raise ValueError("Anweisungen der vorherigen Korrekturplanung für die aktuelle Schleife fehlen")
    selected = correction.get("instructions", {}).get(str(phase))
    if not isinstance(selected, list) or not selected:
        raise ValueError("Die aktuelle Phase benötigt ihre eigenen vollständigen Korrekturanweisungen")
    return phase_model_data(selected)


def iteration_phase_context(progress, phase):
    number = progress.state["pipeline"]["round"]
    results = iteration_phase_results(progress.state)
    preceding = {
        name: phase_model_data(value)
        for name, value in results.items()
        if int(name) in project_phases and project_phases[int(name)] < project_phases[phase]
    }
    context = {"round": number, "phase": project_phases[phase], "instructions": iteration_instructions(progress.state, phase), "results": preceding}
    if number == 1 or progress.state["pipeline"].get("policy", 1) >= 5:
        context["request"] = deepcopy(progress.brief)
    return context


def record_iteration_result(progress, phase, result):
    results = deepcopy(progress.state.get("phase_results", {}))
    current = results.setdefault(str(progress.state["pipeline"]["round"]), {})
    current[str(phase)] = deepcopy(result)
    progress.save(progress.state["stage"], phase_results=results)


def record_iteration_area(progress, area, result, phase_result):
    results = deepcopy(progress.state.get("phase_results", {}))
    current = results.setdefault(str(progress.state["pipeline"]["round"]), {})
    current["4"] = deepcopy(phase_result)
    fields = (
        "status",
        "evidence",
        "findings",
        "instruction_checks",
        "sample",
        "checked_elements",
        "errors",
        "interesting",
        "notes",
        "categories_ready",
        "model_calls",
        "execution_errors",
        "inherited_phase_errors",
        "not_checked_pages",
        "evaluation_incomplete",
        "not_executed",
        "view_inspection",
    )
    overview = {key: result[key] for key in fields if key in result}
    record_round_action(
        progress,
        4,
        "inspection:" + area,
        result["status"],
        reason=json.dumps(overview, ensure_ascii=False),
        checkpoint={"phase_results": results},
    )
