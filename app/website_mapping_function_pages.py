from app.website_mapping_function_schema import function_assignment_schema
from app.website_planning_instructions import mapping_instructions
from app.website_planning_state import planning_response, record_planning_findings, save_stage
from app.website_planning_validation import indexed_records


def map_page_functions(progress, stage, context, elements):
    pages = dict(stage["data"].get("page_functions", {}))
    completed = set(stage.get("function_batches", []))
    instructions = mapping_instructions + (
        " Ordne jetzt ausschließlich die tatsächlich auf target_page vorgesehenen öffentlichen Besucherfunktionen zu. "
        "Eine gemeinsam verwendete Quelldatei oder ein Bild aus einer interaktiven Funktion weist der Zielseite nicht "
        "automatisch die gesamte Originalfunktion zu. Wähle die Funktionen bewusst nach Besucheraufgabe und Originalbelegen. "
        "Nenne nur beauftragte Kennungen und begründe jede tatsächliche Zuordnung. Reine Hilfsskripte ohne eigene Besucheraufgabe "
        "werden nicht als zusätzliche Besucherfunktionen gezählt. Nicht zugeordnete Funktionen werden anschließend gesondert bewertet."
    )
    for page in context["design"]["pages"]:
        assigned = {key for key, element in elements.items() if any(place["page_id"] == page["id"] for place in element["placements"])}
        candidates = [function for function in context["functions"] if assigned.intersection(function["visitor_positions"])]
        selected = {function["id"]: function for function in pages.get(page["id"], [])}
        for start in range(0, len(candidates), 64):
            key = page["id"] + ":" + str(start)
            if key in completed:
                continue
            batch = candidates[start : start + 64]
            stage = save_stage(progress, "MAPPING", stage, current_page=page["id"])
            result = planning_response(
                progress,
                instructions,
                function_assignment_schema([function["id"] for function in batch]),
                {
                    **context,
                    "functions": batch,
                    "target_page": page,
                    "elements": [elements[identifier] for identifier in sorted(assigned)],
                    "previous_findings": [finding for finding in context["previous_findings"] if finding.get("page_id") in {None, page["id"]}],
                },
            )
            proposed = indexed_records(result["functions"])
            originals = {function["id"]: function for function in batch}
            selected.update({identifier: {**originals[identifier], "mapping_reason": entry["reason"]} for identifier, entry in proposed.items()})
            pages[page["id"]] = list(selected.values())
            completed.add(key)
            record_planning_findings(progress, "MAPPING", result["findings"])
            corrections = [*stage["data"].get("corrections", []), *result["corrections"]]
            stage = save_stage(
                progress,
                "MAPPING",
                stage,
                data={**stage["data"], "page_functions": pages, "corrections": corrections},
                function_batches=sorted(completed),
            )
        pages.setdefault(page["id"], [])
    return stage, pages
