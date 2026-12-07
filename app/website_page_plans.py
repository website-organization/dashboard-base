from copy import deepcopy

from app.original_catalogue_storage import load_original_catalogue
from app.rebuild_original_materials import original_planning_methods
from app.website_page_plan_elements import bind_page_elements
from app.website_planning_instructions import page_plan_instructions
from app.website_planning_materials import planning_materials
from app.website_planning_schema import page_plan_schema
from app.website_planning_state import (
    begin_stage,
    finish_stage,
    planning_corrections,
    planning_response,
    record_planning_findings,
    require_stage,
    save_stage,
)
from app.website_planning_validation import validate_page_plan


def prepare_website_page_plans(progress):
    design, mapping = require_stage(progress, "DESIGN"), require_stage(progress, "MAPPING")
    context = {
        "design": design,
        "materials": planning_materials(progress.state),
        "previous_findings": planning_corrections(progress.state, "PAGE_PLANS"),
    }
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    stage = begin_stage(progress, "PAGE_PLANS", {**context, "mapping": mapping})
    if stage["status"] == "COMPLETED":
        return stage
    plans = deepcopy(stage["data"].get("pages", {}))
    corrections = list(stage["data"].get("corrections", []))
    global_page = {"id": "__global__", "title": "Gesamtplan", "elements": [], "functions": []}
    for page in [*mapping["pages"], global_page]:
        if page["id"] in plans:
            continue
        function_ids = [function["id"] for function in page["functions"]]
        methods = {"STATIC_NATIVE"}
        for index in page.get("source_pages", []):
            methods.update(original_planning_methods(context["materials"], progress.state["source"]["pages"][index]))
        if context["materials"].get("form_backend"):
            methods.add("OWN_FORM_BACKEND")
        schema = page_plan_schema([element["id"] for element in page["elements"]], function_ids, sorted(methods))
        stage = save_stage(progress, "PAGE_PLANS", stage, current_page=page["id"])
        result = planning_response(
            progress,
            page_plan_instructions,
            schema,
            {
                **context,
                "mapping": mapping,
                "target_page": page,
                "available_methods": sorted(methods),
                "previous_findings": [finding for finding in context["previous_findings"] if finding.get("page_id") in {None, page["id"]}],
                "original_elements": [item for item in catalogue["items"] if item["id"] in {element["id"] for element in page["elements"]}],
                "completed_page_plans": plans if page is global_page else {},
            },
        )
        validate_page_plan(result, page["elements"], function_ids)
        bind_page_elements(result, page)
        planned = {function["id"] for function in result["functions"]}
        for function in page["functions"]:
            if function["id"] not in planned:
                result["findings"].append(
                    {
                        "owner": "PAGE_PLANS",
                        "page_id": page["id"],
                        "subject": function["id"],
                        "reason": "Die konkrete Umsetzung einschließlich Bedienverhalten und Zuständen ist noch nicht eingeplant.",
                        "next_action": "Funktion beim erneuten Versuch des Seitenplans vollständig beschreiben.",
                    }
                )
        record_planning_findings(progress, "PAGE_PLANS", result["findings"])
        corrections.extend({**entry, "page_id": page["id"]} for entry in result["corrections"])
        plans[page["id"]] = {"status": "COMPLETED" if len(planned) == len(function_ids) else "INCOMPLETE", "plan": result}
        stage = save_stage(progress, "PAGE_PLANS", stage, data={"pages": plans, "corrections": corrections})
    return finish_stage(progress, "PAGE_PLANS", stage, {"pages": plans, "corrections": corrections})
