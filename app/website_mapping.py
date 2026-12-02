from copy import deepcopy

from app.original_catalogue_storage import load_original_catalogue
from app.source_function_inventory import inventory_digest
from app.website_mapping_function_dispositions import map_function_dispositions
from app.website_mapping_function_pages import map_page_functions
from app.website_mapping_functions import original_mapping_functions
from app.website_mapping_routes import map_original_routes, mapping_page_sources
from app.website_planning_instructions import mapping_instructions
from app.website_planning_materials import planning_materials
from app.website_planning_schema import mapping_schema
from app.website_planning_state import (
    begin_stage,
    finish_stage,
    planning_corrections,
    planning_response,
    record_planning_findings,
    require_stage,
    save_stage,
)
from app.website_planning_validation import validate_mapping


def merge_mapping(known, incoming):
    for entry in incoming:
        prior = known.get(entry["id"])
        if prior:
            fields = ("necessity", "treatment", "replacement", "original_finding_resolution")
            if any(prior[key] != entry[key] for key in fields):
                raise ValueError("Widersprüchliche Behandlung derselben Originalposition: " + entry["id"])
            places = {(place["page_id"], place["location"]): place for place in prior["placements"]}
            for place in entry["placements"]:
                location = place["page_id"], place["location"]
                if location in places and places[location] != place:
                    raise ValueError("Widersprüchlicher Einsatzort derselben Originalposition")
                places[location] = place
            entry = {**prior, "placements": list(places.values())}
        known[entry["id"]] = entry


def map_original_batch(progress, context, items, page, known):
    page_ids = [entry["id"] for entry in context["design"]["pages"]]
    instructions = mapping_instructions
    if page:
        instructions += (
            " Bearbeite ausschließlich target_page. Nimm nur die Originalelemente auf, die hier eingesetzt werden sollen. "
            "Nicht zugeordnete Originalelemente bleiben in diesem Teilaufruf aus elements heraus und werden separat bewertet. "
            "Nutze ausschließlich diese Zielseite in placements; verwirf hier keine Elemente."
        )
        page_ids = [page["id"]]
    result = planning_response(
        progress,
        instructions,
        mapping_schema([item["id"] for item in items], page_ids),
        {
            **context,
            "original_elements": items,
            "target_page": page,
            "previous_findings": [
                finding for finding in context["previous_findings"] if page is None or finding.get("page_id") in {None, page["id"]}
            ],
            "previous_decisions": [known[item["id"]] for item in items if item["id"] in known],
        },
    )
    selected = {entry["id"] for entry in result["elements"]}
    if page and any(entry["treatment"] == "DISCARD" for entry in result["elements"]):
        raise ValueError("Seitenspezifisches Mapping darf keine globalen Verwerfungen vorwegnehmen")
    validate_mapping(result, [item for item in items if item["id"] in selected] if page else items)
    return result


def prepare_website_mapping(progress):
    design = require_stage(progress, "DESIGN")
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    functions = original_mapping_functions(progress.state["source"], catalogue)
    context = {
        "design": design,
        "source": progress.state["source"],
        "capture": {key: value for key, value in progress.state.items() if key.startswith("original_")},
        "functions": functions,
        "materials": planning_materials(progress.state),
        "original_image_information": progress.state.get("original_image_information"),
        "previous_findings": planning_corrections(progress.state, "MAPPING"),
    }
    stage = begin_stage(progress, "MAPPING", {**context, "catalogue": catalogue})
    if stage["status"] == "COMPLETED":
        return stage
    stage = save_stage(progress, "MAPPING", stage, catalogue_sha256=inventory_digest(catalogue))
    known = deepcopy(stage["data"].get("elements", {}))
    completed = set(stage.get("completed_batches", []))
    corrections = list(stage["data"].get("corrections", []))
    batches = [catalogue["items"][start : start + 64] for start in range(0, len(catalogue["items"]), 64)]
    for page in [*design["pages"], None]:
        for index, batch in enumerate(batches):
            key = f"page:{page['id']}:batch:{index}" if page else f"remaining:{index}"
            if key in completed:
                continue
            items = batch if page else [item for item in batch if item["id"] not in known]
            stage = save_stage(progress, "MAPPING", stage, current_page=page["id"] if page else None)
            if items:
                result = map_original_batch(progress, context, items, page, known)
                merge_mapping(known, result["elements"])
                record_planning_findings(progress, "MAPPING", result["findings"])
                corrections.extend(result["corrections"])
            completed.add(key)
            stage = save_stage(
                progress,
                "MAPPING",
                stage,
                data={"elements": known, "functions": functions, "corrections": corrections, "routes": stage["data"].get("routes", {})},
                completed_batches=sorted(completed),
            )
    elements = list(known.values())
    validate_mapping({"elements": elements}, catalogue["items"])
    stage, routes = map_original_routes(progress, stage, context, known, catalogue)
    stage, page_functions = map_page_functions(progress, stage, context, known)
    stage, dispositions = map_function_dispositions(progress, stage, context, known, page_functions)
    pages = []
    for page in design["pages"]:
        assigned = [entry for entry in elements if any(place["page_id"] == page["id"] for place in entry["placements"])]
        pages.append(
            {
                **page,
                "status": "COMPLETED",
                "source_pages": mapping_page_sources(page, known, catalogue),
                "elements": assigned,
                "functions": page_functions[page["id"]],
            }
        )
    discarded = [entry for entry in elements if entry["treatment"] == "DISCARD"]
    return finish_stage(
        progress,
        "MAPPING",
        stage,
        {
            "pages": pages,
            "elements": known,
            "discarded": discarded,
            "routes": routes,
            "function_dispositions": dispositions,
            "corrections": stage["data"].get("corrections", []),
        },
    )
