from copy import deepcopy

from app.function_plan_schema import function_plan_schema, strict_object
from app.website_browser_case_validation import validate_browser_cases
from app.website_browser_downloads import bind_browser_downloads, browser_download_materials
from app.website_browser_forms import bind_browser_forms, browser_form_materials
from app.website_browser_payload import browser_page_payload as browser_page_payload
from app.website_browser_plan_repair import assess_browser_plan
from app.website_inspection_sampling import browser_sample_target, inspection_instructions_context
from app.website_planning_validation import validate_schema
from app.website_project_agents import phase_rule_section

inspection_step_kinds = {
    "click",
    "contextclick",
    "resize",
    "fill",
    "select",
    "check",
    "uncheck",
    "press",
    "hover",
    "drag",
    "wheel",
    "download",
    "form",
    "text",
    "value",
    "count",
    "visible",
    "hidden",
    "attribute",
    "range",
    "size",
    "url",
}


def browser_program_schema():
    step = deepcopy(function_plan_schema()["properties"]["cases"]["items"]["properties"]["steps"]["items"])
    step["properties"]["kind"]["enum"] = sorted(inspection_step_kinds)
    scenario = strict_object(
        {
            "id": {"type": "string", "pattern": "^[a-z0-9][a-z0-9_-]{0,63}$"},
            "description": {"type": "string", "minLength": 1, "maxLength": 1000},
            "widths": {"type": "array", "minItems": 1, "maxItems": 2, "items": {"type": "integer", "enum": [1440, 390]}},
            "covers": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "steps": {"type": "array", "minItems": 1, "maxItems": 48, "items": step},
        }
    )
    return strict_object({"cases": {"type": "array", "minItems": 1, "items": scenario}})


def iteration_browser_targets(context):
    results = context["results"]
    design = results.get("5", {}).get("data", {}).get("design", {})
    mapping = results.get("6", {}).get("data", {}).get("mapping", {})
    pages = design.get("pages", [])
    assigned = {page["id"]: page for page in mapping.get("pages", [])}
    if not pages or set(assigned) != {page["id"] for page in pages}:
        raise ValueError("Vorschauprüfung benötigt sämtliche Zielseiten des aktuellen Designs und Mappings")
    kinds = mapping.get("element_kinds", {})
    targets = []
    for page in pages:
        own = assigned[page["id"]]
        if own["path"] != page["path"]:
            raise ValueError("Design und Mapping verwenden widersprüchliche Seitenpfade")
        targets.append(browser_sample_target(context, page, design, own, kinds))
    if len({entry["page"]["path"] for entry in targets}) != len(targets):
        raise ValueError("Aktuelles Design verwendet doppelte Seitenpfade")
    return targets


def browser_program_prompt(context, target, workspace, snapshot=None):
    downloads = browser_download_materials(context, target, workspace)
    forms = browser_form_materials(context, target)
    prompt = {
        "inspection_stage": "PLAN",
        "instructions": (phase_rule_section(4, "BROWSER")),
        "context": inspection_instructions_context(context, (2,)),
        "target": target,
        "website_files": workspace.snapshot() if snapshot is None else snapshot,
        "available_downloads": downloads,
        "available_forms": forms,
    }
    return prompt, downloads, forms


def prepare_browser_program(context, target, workspace):
    prompt, downloads, forms = browser_program_prompt(context, target, workspace)
    return assess_browser_plan(prompt, browser_program_schema(), lambda result: validate_browser_program(result, target, downloads, forms))


def validate_browser_program(result, target, downloads, forms):
    validate_schema(result, browser_program_schema())
    cases = result["cases"]
    if not cases:
        raise ValueError("Vorschauprüfung muss eine nicht leere Stichprobe abdecken")
    validate_browser_cases(cases, target)
    covered = {item for case in cases for item in case["covers"]}
    selected = {identifier.removeprefix("function:") for identifier in covered if identifier.startswith("function:")}
    selected.update(step["value"] for case in cases for step in case["steps"] if step["kind"] in {"download", "form"})
    return bind_browser_forms(
        bind_browser_downloads(result, {key: entry for key, entry in downloads.items() if key in selected}),
        {key: entry for key, entry in forms.items() if key in selected},
    )
