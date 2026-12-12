from functools import partial

from app.function_plan_schema import strict_object
from app.inspection_prerequisites import InspectionNotCheckable
from app.source_function_inventory import inventory_digest
from app.website_browser_page_selection import select_browser_pages, selected_browser_design
from app.website_browser_plan_repair import assess_browser_plan
from app.website_browser_program import browser_program_prompt, browser_program_schema, validate_browser_program
from app.website_browser_source_selection import browser_planning_target, selected_browser_files
from app.website_inspection_sampling import selected_browser_target
from app.website_inspection_trace import inspection_update
from app.website_planning_validation import validate_schema


def browser_plan_elements(pages, inherited):
    elements = [
        {"id": page_id + ":" + case["id"], "label": case["description"], "check": page["path"] + " · " + ", ".join(map(str, case["widths"])) + " px"}
        for page_id, page in pages.items()
        for case in page["program"]["cases"]
    ]
    elements.extend(
        {"id": identifier, "label": "Seitenlayout", "check": finding["evidence"]}
        for page_id, page in pages.items()
        for finding in page.get("findings", [])
        for identifier in finding["element_ids"]
        if identifier.startswith(f"{page_id}:layout:")
    )
    elements.extend(
        {
            "id": entry["id"],
            "label": entry.get("problem") or entry.get("reason") or entry["id"],
            "check": "Übernommenen Hinweis anhand der aktuellen Vorschau einordnen",
            "origin": "INHERITED",
        }
        for entry in inherited
    )
    if len({entry["id"] for entry in elements}) != len(elements):
        raise ValueError("Vorschau-Prüfliste enthält doppelte Elementkennungen")
    return elements


def browser_phase_errors(inherited):
    return [entry for entry in inherited if entry.get("code") in {"implementation-failed", "phase_execution-failed"}]


def prepare_browser_programs(context, targets, workspace, inherited, progress=None, state=None):
    snapshot = workspace.snapshot()
    fingerprint = inventory_digest({"context": context, "files": snapshot, "inherited": inherited})
    saved = (state or {}).get("planning", {})
    if saved.get("fingerprint") != fingerprint:
        selected, reason = select_browser_pages(context, targets, workspace, inherited)
        saved = {"fingerprint": fingerprint, "selected": [target["page"]["id"] for target in selected], "reason": reason, "pages": {}}
    selected = [target for target in targets if target["page"]["id"] in saved["selected"]]

    def checkpoint():
        if progress is not None and state is not None:
            state["planning"] = saved
            progress.save("ITERATION_BROWSER_PLANNING", iteration_browser=state)

    checkpoint()
    for target in selected:
        identifier = target["page"]["id"]
        if identifier in saved["pages"]:
            continue
        files = selected_browser_files(snapshot, [target])
        prompt, downloads, forms = browser_program_prompt(context, target, workspace, files)
        materials = {identifier: {"target": browser_planning_target(target), "available_downloads": downloads, "available_forms": forms}}
        schema = strict_object(
            {"pages": strict_object({identifier: browser_program_schema()}), "selection_reason": {"type": "string", "minLength": 1}}
        )
        prompt = {
            "inspection_stage": "PLAN",
            "target": {"page": target["page"]},
            "instructions": prompt["instructions"]
            + (
                " Die Seitenauswahl ist abgeschlossen. Plane ausschließlich für diese eine Seite eine kleine konkrete Stichprobe "
                "von Inhalten und Funktionen. Andere Zielseiten sind nur Navigationskontext. Liefere die Prüffälle dieser Seite "
                "vollständig in dieser Antwort. Prüfe noch keine Fehler."
            ),
            "context": prompt["context"],
            "design": selected_browser_design(target["design"], [target]),
            "page_selection_reason": saved["reason"],
            "selected_pages": [entry["page"] for entry in selected],
            "website_files": prompt["website_files"],
            "pages": materials,
            "inherited": inherited,
        }
        validate = partial(validate_browser_programs, schema=schema, targets=[target], materials=materials)
        pages, _ = assess_browser_plan(prompt, schema, validate)
        saved["pages"].update(pages)
        checkpoint()
    pages = saved["pages"]
    inspection_update(checked_elements=browser_plan_elements(pages, inherited), categories_ready=False, selection_reason=saved["reason"])
    return pages


def validate_browser_programs(result, schema, targets, materials):
    validate_schema(result, schema)
    pages = {}
    for target in targets:
        identifier = target["page"]["id"]
        own = materials[identifier]
        if not result["pages"][identifier]["cases"]:
            continue
        selected = selected_browser_target(target, result["pages"][identifier])
        try:
            program = validate_browser_program(result["pages"][identifier], target, own["available_downloads"], own["available_forms"])
        except InspectionNotCheckable:
            raise
        except ValueError as error:
            cases = ", ".join(case["id"] for case in result["pages"][identifier]["cases"])
            raise ValueError(f"Seite {target['page']['path']}, Prüffälle {cases}: {error}") from error
        pages[identifier] = {"program": program, "sample": selected["sample"], "path": target["page"]["path"]}
    if not pages:
        raise ValueError("Das Modell muss eine nicht leere Vorschau-Stichprobe festlegen")
    return pages, result
