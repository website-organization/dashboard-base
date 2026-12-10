from copy import deepcopy

from app.agent_assessment import assess_source_functions
from app.function_plan_schema import strict_object
from app.source_function_inventory import inventory_digest
from app.website_planning_validation import validate_schema
from app.website_project_agents import build_phase_instructions, phase_rule_section

failure_instructions = phase_rule_section(0, "BEFUNDE")


def failure_schema():
    text = {"type": "string"}
    decision = strict_object(
        {
            "id": {"type": "string", "minLength": 1},
            "is_original_execution_failure": {"type": "boolean"},
            "intent_is_clear": {"type": "boolean"},
            "function_ids": {"type": "array", "items": {"type": "string", "minLength": 1}},
            "intended_behavior": text,
            "evidence": text,
        }
    )
    return strict_object({"findings": {"type": "array", "items": decision}})


def classify_original_failures(progress, data, findings):
    functions = data.get("functions", [])
    if not functions:
        return findings
    candidates = [
        entry
        for entry in findings
        if entry.get("status") == "OPEN"
        and entry["path"].startswith("original_audit/pages/")
        and (
            entry.get("kind") == "RENDER_ERROR"
            or entry.get("kind", "").startswith("RESOURCE_")
            or entry.get("kind", "").startswith("CAPTURED_")
            and entry["kind"].endswith("_NOT_RENDERED")
        )
    ]
    if not candidates:
        return findings
    source = data["source"]
    pages = {int(entry["path"].rsplit("/", 1)[1]) for entry in candidates}
    materials = {"pages": {str(index): source["pages"][index] for index in pages}, "functions": functions, "findings": candidates}
    identity = inventory_digest({"round": progress.context["round"], "materials": materials})
    saved = progress.state.get("original_failure_classification", {})
    decision = saved.get("result") if saved.get("sha256") == identity else None
    if decision is None:
        prompt = {
            "instructions": failure_instructions,
            "phase_rules": build_phase_instructions(0, progress.build_id),
            "context": progress.context,
            **materials,
        }
        decision = assess_source_functions(prompt, failure_schema(), document_input=True)
    validate_schema(decision, failure_schema())
    classified = apply_failure_classification(findings, candidates, functions, decision)
    record = {
        "sha256": identity,
        "source_sha256": inventory_digest(source),
        "audit_sha256": inventory_digest(progress.state.get("original_audit", {})),
        "result": decision,
        "findings": classified,
    }
    if saved != record:
        progress.save("SOURCE_READY", original_failure_classification=record)
    return classified


def apply_failure_classification(findings, candidates, functions, decision):
    expected = {entry["id"]: entry for entry in candidates}
    decisions = {entry["id"]: entry for entry in decision["findings"]}
    if len(decisions) != len(decision["findings"]) or set(decisions) != set(expected):
        raise ValueError("Einordnung muss jeden aktuellen Originalbefund genau einmal bewerten")
    notes = {}
    for identifier, entry in decisions.items():
        page = int(expected[identifier]["path"].rsplit("/", 1)[1])
        available = {function["id"] for function in functions if function["source_page"] == page}
        if len(set(entry["function_ids"])) != len(entry["function_ids"]) or not set(entry["function_ids"]) <= available:
            raise ValueError("Originalfehler verweist auf keine erfasste Funktion derselben Originalseite")
        if not entry["intent_is_clear"]:
            continue
        if not entry["function_ids"] or not entry["intended_behavior"].strip() or not entry["evidence"].strip():
            raise ValueError("Dokumentierter Originalfehler benötigt eine eindeutig erkannte Funktion, Absicht und Originalbelege")
        notes[identifier] = {
            "status": "DOCUMENTED",
            "classification": "ORIGINAL_EXECUTION_FAILURE" if entry["is_original_execution_failure"] else "RECOGNIZED_ORIGINAL_FUNCTION",
            "function_ids": entry["function_ids"],
            "intended_behavior": entry["intended_behavior"],
            "recognition_evidence": entry["evidence"],
            "expected": "Erkannte Funktion im Mapping berücksichtigen und in der neuen Vorschau funktionsfähig umsetzen",
        }
    return [{**deepcopy(finding), **notes.get(finding["id"], {})} for finding in findings]
