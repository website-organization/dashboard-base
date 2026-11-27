from app.acceptance_criteria import criteria
from app.browser_program import browser_program_identity, function_program_files
from app.function_plan_schema import function_plan_schema
from app.presentation_assessment import presentation_program_sha256
from app.rendered_media_quality import quality_program
from app.source_function_components import function_website_identity
from app.source_function_forms import function_form_identity
from app.source_function_inventory import inventory_digest


def rebuild_planning_identity(review):
    if review.get("update_plan") is not None:
        return {"update_plan": inventory_digest(review["update_plan"])}
    plan = review.get("rebuild_plan", {})
    if plan.get("status") not in {"APPROVED", "PLANNED"}:
        return None
    return {
        "source_sha256": plan["source_sha256"],
        "materials_sha256": plan["materials_sha256"],
        "records": {key: entry["record_sha256"] for key, entry in plan["pages"].items()},
    }


def bound_function_planner(program, rebuild):
    return inventory_digest({"program_sha256": program, "rebuild_plan": rebuild}) if rebuild is not None else program


def function_program(instructions):
    return inventory_digest(
        {
            "instructions": instructions,
            "browser_program": browser_program_identity(),
            "function_program": function_program_files(),
            "criteria": list(criteria),
            "schema": function_plan_schema(),
            "presentation_program_sha256": presentation_program_sha256(),
            "rendered_media_program_sha256": quality_program(),
        }
    )


def function_planner_identity(review, instructions):
    program = function_program(instructions)
    return bound_function_planner(program, rebuild_planning_identity(review))


def initial_function_planning(review, inventory, site_sha256, components, information, downloads, instructions):
    form_backend, components_sha256 = function_form_identity(review), inventory_digest(components or [])
    program = function_program(instructions)
    rebuild = rebuild_planning_identity(review)
    identity = {
        "source_sha256": inventory["source_sha256"],
        "website_sha256": function_website_identity(site_sha256, components or [], information, downloads, form_backend),
        "planner_sha256": bound_function_planner(program, rebuild),
        "program_sha256": program,
        "rebuild_plan_identity": rebuild,
    }
    saved = review.get("function_planning", {})
    compatible = saved.get("program_sha256", saved.get("planner_sha256")) == program and saved.get("planner_sha256") == bound_function_planner(
        program, saved.get("rebuild_plan_identity")
    )
    known = saved.get("pages", {}) if compatible else {}
    known_inputs = saved.get("page_inputs", {}) if compatible else {}
    if all(saved.get(key) == value for key, value in identity.items()):
        plans, support = dict(saved.get("pages", {})), dict(saved.get("support_scripts", {}))
    else:
        plans, support = {}, dict(saved.get("support_scripts", {})) if compatible else {}
    inputs = {key: known_inputs[key] for key in plans if key in known_inputs}
    return form_backend, components_sha256, identity, saved, known, known_inputs, plans, support, inputs
