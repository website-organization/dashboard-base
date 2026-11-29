from copy import deepcopy

from app.agent_assessment import assess_source_functions
from app.function_bound_schema import bound_function_plan_schema
from app.function_case_protocol import validate_function_plan
from app.function_plan_schema import strict_object
from app.rebuild_scope_progress import model_feedback, model_progress
from app.source_function_inventory import inventory_digest

revision_instructions = (
    "Überarbeite den vorhandenen unabhängigen Prüfplan gezielt statt ihn neu zu schreiben. "
    "Der Änderungsvertrag ersetzt nur das Ausgabeformat; die Vollständigkeitsregeln gelten für den zusammengesetzten Plan. "
    "Prüfe anhand des aktuellen Originals, Nachbauplans und umgesetzten HTML-, Style- und Skriptquellcodes, "
    "welche bestehenden Fälle weiterhin gültig sind. "
    "Übernimm unveränderte Fälle über retained_cases ausschließlich per Kennung; ihre Schritte werden bytegleich übernommen. "
    "Gib unter cases nur tatsächlich korrigierte Fälle mit gleicher Kennung und zusätzlich benötigte neue Fälle aus. "
    "Gib unter capabilities nur neue oder geänderte Zuordnungen aus. Nicht genannte bestehende Zuordnungen bleiben erhalten. "
    "Jeder bisherige Fall muss genau einmal als retained_cases, ersetzter Fall in cases oder begründet in remove_cases vorkommen. "
    "Entferne Fälle nur für tatsächlich entfallene Originalfähigkeiten, genehmigte Ersetzungen oder belegte redundante Abdeckung. "
    "Ein Browserfehler darf nicht durch Weglassen seiner Anforderung oder Abschwächen des Soll-Ergebnisses verschwinden. "
    "Prüfe auch geänderte gemeinsame Komponenten und Nebenwirkungen auf bisher erfolgreiche Fälle. "
    "Der zusammengesetzte Plan muss weiterhin jede aktuelle Originalfähigkeit und alle verbindlichen Nachbauentscheidungen abdecken. "
    "Vergangene Browserbefunde stehen gegebenenfalls im approved_rebuild_plan. Eine Planänderung ist kein bestandenes Browserergebnis."
)


def revision_schema(inventory, previous):
    full = bound_function_plan_schema(inventory)
    capabilities = deepcopy(full["properties"]["capabilities"])
    capabilities["minItems"] = 0
    identifier = {"type": "string", "minLength": 1, "maxLength": 64}
    identifiers = [entry["id"] for entry in previous["cases"]]
    if identifiers:
        identifier["enum"] = identifiers
    return strict_object(
        {
            "capabilities": capabilities,
            "cases": full["properties"]["cases"],
            "retained_cases": {"type": "array", "maxItems": len(identifiers), "items": identifier},
            "remove_cases": {
                "type": "array",
                "maxItems": len(identifiers),
                "items": strict_object({"id": identifier, "reason": {"type": "string", "minLength": 1, "maxLength": 2000}}),
            },
        }
    )


def compose_revision(previous, change, inventory):
    if not isinstance(change, dict) or set(change) != {"capabilities", "cases", "retained_cases", "remove_cases"}:
        raise ValueError("Gezielte Prüfplanänderung benötigt Ergänzungen und die vollständige Entscheidung über vorhandene Fälle")
    if any(not isinstance(change[key], list) for key in change):
        raise ValueError("Prüfplanänderung benötigt begrenzte Listen")
    old_cases = {entry["id"]: entry for entry in previous["cases"]}
    if any(old_cases.get(entry.get("id")) == entry for entry in change["cases"] if isinstance(entry, dict)):
        raise ValueError("Unveränderte Prüffälle müssen per retained_cases übernommen und dürfen nicht erneut ausgegeben werden")
    replacements = [entry.get("id") for entry in change["cases"] if isinstance(entry, dict)]
    retained = change["retained_cases"]
    removed = []
    for entry in change["remove_cases"]:
        if not isinstance(entry, dict) or set(entry) != {"id", "reason"} or not isinstance(entry["reason"], str) or not entry["reason"].strip():
            raise ValueError("Entfernter Prüffall benötigt eine konkrete Begründung")
        removed.append(entry["id"])
    decisions = [*retained, *removed, *[identifier for identifier in replacements if identifier in old_cases]]
    if any(not isinstance(identifier, str) for identifier in decisions) or len(decisions) != len(set(decisions)) or set(decisions) != set(old_cases):
        raise ValueError("Jeder bestehende Prüffall benötigt genau eine eindeutige Übernahme-, Änderungs- oder Entfernungsentscheidung")
    capabilities = {entry["id"]: deepcopy(entry) for entry in previous["capabilities"]}
    changed_ids = [entry.get("id") for entry in change["capabilities"] if isinstance(entry, dict)]
    if len(changed_ids) != len(set(changed_ids)):
        raise ValueError("Geänderte Originalfähigkeiten sind doppelt zugeordnet")
    capabilities.update({entry["id"]: deepcopy(entry) for entry in change["capabilities"]})
    cases = [deepcopy(old_cases[identifier]) for identifier in retained] + deepcopy(change["cases"])
    return validate_function_plan({"capabilities": list(capabilities.values()), "cases": cases}, inventory)


def revise_function_plan(prompt, inventory, previous, revisions=None):
    identifiers = {entry["id"] for page in inventory["pages"] for entry in page["capabilities"]}
    capabilities = [entry for entry in previous["capabilities"] if entry["id"] in identifiers]
    referenced = {identifier for entry in capabilities for identifier in entry["case_ids"]}
    seed = {"capabilities": capabilities, "cases": [entry for entry in previous["cases"] if entry["id"] in referenced]}
    request = {**prompt, "revision_instructions": revision_instructions, "previous_test_plan": seed}
    for attempt in range(2):
        with model_progress(attempt + 1):
            change = assess_source_functions(request, revision_schema(inventory, seed))
        try:
            result = compose_revision(seed, change, inventory)
            if revisions is not None:
                revisions.append({"previous": inventory_digest(seed), "current": inventory_digest(result), "changes": deepcopy(change)})
            return result
        except (ValueError, KeyError, TypeError) as error:
            model_feedback(error)
            if attempt:
                raise ValueError("Gezielte Prüfplanänderung ist unvollständig: " + str(error)) from error
            request = {**request, "validation_feedback": {"message": str(error), "previous_response": change}}
    raise ValueError("Gezielte Prüfplanänderung fehlt")
