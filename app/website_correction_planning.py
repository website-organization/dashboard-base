import json
from copy import deepcopy

from app.agent_assessment import assess_source_functions
from app.pipeline_round_actions import finish_pipeline_phase, record_round_action
from app.website_correction_schema import correction_phases, correction_schema, inspection_areas
from app.website_iteration_context import iteration_phase_context, iteration_phase_results, record_iteration_result
from app.website_pipeline_state import pipeline_phase
from app.website_planning_validation import validate_schema

correction_instructions = (
    "Übersetze die offenen Befunde der aktuellen Prüfung in konkrete Anweisungen für die nächste Schleife. "
    "Jede Anweisung benötigt Problem, erforderliche Änderung, erwartetes Ergebnis und sämtliche dafür benötigten Kontextinformationen. "
    "Die nächste Schleife erhält keine früheren Phasenergebnisse als zusätzliche Eingabe. Übernimm deshalb benötigte Informationen "
    "vollständig in context, auch für Phasen ohne fachliche Änderung. Eine Referenz auf ein früheres Phasenergebnis ersetzt seinen Inhalt nicht. "
    "Jede Phase darf ausschließlich ihre eigenen Anweisungen und die Ergebnisse vorangegangener Phasen derselben Schleife verwenden. "
    "Berücksichtige auch die an diese Korrekturplanung selbst gerichteten aktuellen Anweisungen. "
    "Verteile Korrekturen an die tatsächlich zuständigen Phasen. Benenne pro geprüftem Bereich alle hierfür beauftragten Phasen. "
    "Erfinde keine Befunde. Ändere keine Prüfregeln und schwäche keine fachlichen Erwartungen ab. "
    "Für unveränderte Bereiche ordne die unverändert benötigten Informationen und erwarteten Ergebnisse den passenden Phasen zu."
)


def prepare_iteration_corrections(progress):
    completed = iteration_phase_results(progress.state).get("8")
    if completed:
        progress.save("CORRECTIONS_PLANNED", correction_plan=completed)
        if not progress.state["pipeline"]["rounds"][-1]["phases"]["8"].get("finished_at"):
            finish_pipeline_phase(progress, 8)
        return completed
    pipeline_phase(progress, 8)
    context = iteration_phase_context(progress, 8)
    inspection = context["results"].get("4", {})
    areas = inspection.get("areas", {})
    if set(areas) != set(inspection_areas):
        raise ValueError("Korrekturplanung benötigt sämtliche Teilbereiche der aktuellen Prüfung")
    issues = [finding for entry in areas.values() for finding in entry.get("findings", []) if finding.get("status", "OPEN") == "OPEN"]
    for area in inspection_areas:
        correction_progress(progress, area, "RUNNING", {"planned": False})
    if not issues and areas and all(entry.get("status") == "PASSED" for entry in areas.values()):
        result = {"for_round": progress.state["pipeline"]["round"] + 1, "instructions": {}, "areas": {}, "required": False}
        for area in inspection_areas:
            result["areas"][area] = {"required": False, "phases": []}
            correction_progress(progress, area, "COMPLETED", {"required": False, "planned": False})
        record_iteration_result(progress, 8, result)
        finish_pipeline_phase(progress, 8)
        return result
    following = progress.state["pipeline"]["round"] + 1
    draft = progress.state.get("correction_draft") or {}
    result = (
        deepcopy(draft["result"])
        if draft.get("for_round") == following
        else assess_source_functions({"instructions": correction_instructions, "context": context}, correction_schema(), document_input=True)
    )
    validate_schema(result, correction_schema())
    known = {finding["id"] for finding in issues}
    covered = set()
    for phase in correction_phases.values():
        for instruction in result["instructions"][str(phase)]:
            selected = set(instruction["finding_ids"])
            if not selected <= known:
                raise ValueError("Korrekturanweisung verweist auf keinen tatsächlichen aktuellen Prüfungsbefund")
            covered.update(selected)
    if covered != known:
        raise ValueError("Jeder offene Prüfungsbefund benötigt eine konkrete Korrekturanweisung")
    for area in inspection_areas:
        findings = {finding["id"] for finding in areas[area].get("findings", []) if finding.get("status", "OPEN") == "OPEN"}
        targets = result["areas"][area]["phases"]
        assigned = {
            identifier for phase in targets for instruction in result["instructions"][str(phase)] for identifier in instruction["finding_ids"]
        }
        if result["areas"][area]["required"] != bool(findings) or not findings <= assigned:
            raise ValueError("Korrekturplanung muss die tatsächlichen Befunde jedes Prüfbereichs vollständig zuordnen")
    progress.save("CORRECTION_PLANNING", correction_draft={"for_round": following, "result": deepcopy(result)})
    for phase in correction_phases.values():
        previous = context["results"].get(str(phase), {})
        result["instructions"][str(phase)][0]["context_data"] = deepcopy(previous.get("data", previous))
    result.update(for_round=following, required=True)
    for area in inspection_areas:
        targets = result["areas"][area]["phases"]
        required = result["areas"][area]["required"]
        instructions = {
            str(phase): [
                {key: instruction[key] for key in ("problem", "change", "expected_result")} for instruction in result["instructions"][str(phase)]
            ]
            for phase in targets
        }
        correction_progress(progress, area, "COMPLETED", {"required": required, "planned": required, "instructions": instructions})
    record_iteration_result(progress, 8, result)
    progress.save("CORRECTIONS_PLANNED", correction_plan=result, correction_draft=None)
    finish_pipeline_phase(progress, 8)
    return result


def correction_progress(progress, area, status, result):
    actions = progress.state["pipeline"]["rounds"][-1]["phases"]["8"].get("actions", [])
    prior = next((entry for entry in actions if entry["name"] == "correction:" + area), {})
    reason = json.dumps(result, ensure_ascii=False)
    if prior.get("status") == "COMPLETED" and (status == "RUNNING" or prior.get("reason") == reason):
        return
    record_round_action(progress, 8, "correction:" + area, status, reason=reason)
