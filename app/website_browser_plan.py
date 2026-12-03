from app.function_plan_schema import strict_object
from app.website_browser_program import browser_program_prompt, browser_program_schema, validate_browser_program
from app.website_inspection_sampling import selected_browser_target
from app.website_inspection_trace import assess_inspection, inspection_update
from app.website_planning_validation import validate_schema


def browser_plan_elements(pages, inherited):
    elements = [
        {"id": page_id + ":" + case["id"], "label": case["description"], "check": page["path"] + " · " + ", ".join(map(str, case["widths"])) + " px"}
        for page_id, page in pages.items()
        for case in page["program"]["cases"]
    ]
    elements.extend(
        {
            "id": entry["id"],
            "label": entry.get("problem") or entry.get("reason") or entry["id"],
            "check": "Übernommenen Hinweis anhand der aktuellen Vorschau einordnen",
        }
        for entry in inherited
    )
    if len({entry["id"] for entry in elements}) != len(elements):
        raise ValueError("Vorschau-Prüfliste enthält doppelte Elementkennungen")
    return elements


def prepare_browser_programs(context, targets, workspace, inherited):
    materials = {}
    snapshot = workspace.snapshot()
    for target in targets:
        prompt, downloads, forms = browser_program_prompt(context, target, workspace, snapshot)
        materials[target["page"]["id"]] = {"target": target, "available_downloads": downloads, "available_forms": forms}
    program_schema = browser_program_schema()
    program_schema["properties"]["cases"]["minItems"] = 0
    schema = strict_object(
        {"pages": strict_object({identifier: program_schema for identifier in materials}), "selection_reason": {"type": "string", "minLength": 1}}
    )
    result = assess_inspection(
        {
            "inspection_stage": "PLAN",
            "instructions": prompt["instructions"]
            + (
                " Begründe deine Stichprobe unter selection_reason. Für nicht ausgewählte Seiten liefere cases=[]. "
                "Erstelle die vollständige Prüfliste in dieser einen Antwort. Prüfe noch keine Fehler."
            ),
            "context": prompt["context"],
            "website_files": prompt["website_files"],
            "pages": materials,
            "inherited": inherited,
        },
        schema,
        document_input=True,
    )
    validate_schema(result, schema)
    pages = {}
    for target in targets:
        identifier = target["page"]["id"]
        own = materials[identifier]
        if not result["pages"][identifier]["cases"]:
            continue
        selected = selected_browser_target(target, result["pages"][identifier])
        pages[identifier] = {
            "program": validate_browser_program(result["pages"][identifier], target, own["available_downloads"], own["available_forms"]),
            "sample": selected["sample"],
            "path": target["page"]["path"],
        }
    if not pages:
        raise ValueError("Das Modell muss eine nicht leere Vorschau-Stichprobe festlegen")
    inspection_update(checked_elements=browser_plan_elements(pages, inherited), categories_ready=False, selection_reason=result["selection_reason"])
    return pages
