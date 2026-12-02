from app.website_mapping_function_schema import function_disposition_schema
from app.website_planning_instructions import mapping_instructions
from app.website_planning_state import planning_response, record_planning_findings, save_stage
from app.website_planning_validation import indexed_records


def map_function_dispositions(progress, stage, context, elements, pages):
    dispositions = dict(stage["data"].get("function_dispositions", {}))
    assigned = {function["id"] for functions in pages.values() for function in functions}
    missing = [function for function in context["functions"] if function["id"] not in assigned and function["id"] not in dispositions]
    for start in range(0, len(missing), 64):
        batch = missing[start : start + 64]
        stage = save_stage(progress, "MAPPING", stage, current_page=None)
        result = planning_response(
            progress,
            mapping_instructions + (
                " Bewerte jetzt jede nicht zugeordnete Originalfunktion genau einmal. SUPPORT_ONLY ist ausschließlich für "
                "anhand des vollständigen bekannten Originalskripts belegte technische Unterstützung ohne eigene Besucheraufgabe "
                "zulässig. Unbekannter Skriptinhalt beweist keine Funktionslosigkeit. UNNECESSARY erfordert die bereits begründete "
                "Verwerfung ihrer ursprünglichen Bedienelemente ohne notwendigen Informations- oder Funktionsnutzen. "
                "Andere nicht zugeordnete Besucherfunktionen bleiben UNRESOLVED mit konkretem Grund. Schwäche keine Besucheraufgabe ab."
            ),
            function_disposition_schema([function["id"] for function in batch]),
            {**context, "functions": batch, "elements": elements, "actual_assignments": pages},
        )
        proposed = indexed_records(result["dispositions"])
        if proposed.keys() != {function["id"] for function in batch}:
            raise ValueError("Jede nicht zugeordnete Originalfunktion benötigt einen nachvollziehbaren Verbleib")
        for function in batch:
            entry = proposed[function["id"]]
            if entry["decision"] == "SUPPORT_ONLY" and (function["kind"] != "SCRIPT" or not function["source"].get("text")):
                raise ValueError("Technische Unterstützung muss anhand des tatsächlich bekannten Originalskripts belegt sein")
            if entry["decision"] == "UNNECESSARY":
                original = [elements[key] for key in function["visitor_positions"]]
                if not original or any(value["necessity"] != "UNNECESSARY" or value["treatment"] != "DISCARD" for value in original):
                    raise ValueError("Eine nicht zugeordnete Besucherfunktion darf nicht ohne begründete Originalentscheidung verschwinden")
            if entry["decision"] == "UNRESOLVED":
                result["findings"].append(
                    {
                        "owner": "MAPPING",
                        "page_id": None,
                        "subject": function["id"],
                        "reason": entry["reason"],
                        "next_action": "Besucheraufgabe anhand der Originalbelege klären und der vorgesehenen Zielseite zuordnen.",
                    }
                )
        dispositions.update(proposed)
        record_planning_findings(progress, "MAPPING", result["findings"])
        stage = save_stage(
            progress,
            "MAPPING",
            stage,
            data={
                **stage["data"],
                "function_dispositions": dispositions,
                "corrections": [*stage["data"].get("corrections", []), *result["corrections"]],
            },
        )
    return stage, dispositions
