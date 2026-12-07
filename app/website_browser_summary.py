import hashlib

from app.website_browser_plan import browser_phase_errors, browser_plan_elements
from app.website_browser_program import iteration_browser_targets
from app.website_inspection_prompts import category_instructions
from app.website_inspection_response import assess_classified_inspection
from app.website_inspection_sampling import inspection_instructions_context, selected_browser_target
from app.website_inspection_stages import category_schema
from app.website_instruction_inspection import instruction_inspection_schema, instruction_targets
from app.website_project_agents import phase_rule_section


def browser_inspection_materials(state, workspace):
    images, pages = [], {}
    for identifier, page in state["pages"].items():
        captures = []
        for capture in page.get("captures", []):
            offset = len(images)
            observed = capture["observed"]
            for image in capture["images"]:
                path = (workspace.directory / image["path"]).resolve()
                if not path.is_relative_to(workspace.directory.resolve()):
                    raise ValueError("Vorschau-Bildbeleg liegt außerhalb des eigenen Projekts")
                content = path.read_bytes()
                if len(content) != image["bytes"] or hashlib.sha256(content).hexdigest() != image["sha256"]:
                    raise ValueError("Vorschau-Bildbeleg wurde nach seiner Aufnahme verändert")
                images.append(content)
            captures.append({**observed, "images": [{**entry, "image": entry["image"] + offset} for entry in observed["images"]]})
        pages[identifier] = {"program": page["program"], "proof": page.get("proof"), "captures": captures}
    return pages, images


def complete_project_browser(context, state, inherited, workspace):
    inherited = [entry for entry in inherited if entry not in browser_phase_errors(inherited)]
    current = inspection_instructions_context(context, (2,))
    targets = instruction_targets(current, "implementation")
    elements = browser_plan_elements(state["pages"], inherited)
    pages, images = browser_inspection_materials(state, workspace)
    required = [finding for page in state["pages"].values() for finding in page.get("findings", [])]
    execution = [entry for page in state["pages"].values() for entry in page.get("execution_errors", [])]
    phase_errors = browser_phase_errors(context["results"].get("2", {}).get("findings", []))
    goals = context["results"].get("2", {}).get("data", {}).get("state", {}).get("project_generation", {}).get("goals", {})
    phase_errors = [
        {
            **entry,
            "code_validation": goals.get(entry.get("page_id"), {}).get("validation"),
            "browser_status": state["pages"].get(entry.get("page_id"), {}).get("status", "NOT_CHECKED"),
        }
        for entry in phase_errors
    ]
    required_ids = {identifier for entry in required for identifier in entry["element_ids"]}
    not_checked = sorted({identifier for entry in execution for identifier in entry["element_ids"]} - required_ids)
    schema = category_schema(instruction_inspection_schema(targets), elements)
    prompt = {
        "inspection_stage": "CHECK",
        "instructions": (phase_rule_section(4, "VORSCHAU_BEWERTUNG") + category_instructions),
        "context": current,
        "targets": [
            selected_browser_target(target, state["pages"][target["page"]["id"]]["program"])
            for target in iteration_browser_targets(context)
            if target["page"]["id"] in state["pages"]
        ],
        "elements": elements,
        "browser": pages,
        "inherited": inherited,
        "required_errors": required,
        "execution_errors": execution,
        "not_checked_element_ids": not_checked,
        "inherited_phase_errors": phase_errors,
        "required_instruction_checks": targets,
        "required_image_inspection": bool(images),
    }
    base = {
        "pages": state["pages"],
        "execution_errors": execution,
        "not_checked_element_ids": not_checked,
        "inherited_phase_errors": phase_errors,
        "not_checked_pages": [target["page"]["path"] for target in iteration_browser_targets(context) if target["page"]["id"] not in state["pages"]],
        "sample": {"mode": "SAMPLE", "page_ids": list(state["pages"]), "pages": {key: page["sample"] for key, page in state["pages"].items()}},
    }
    return assess_classified_inspection(prompt, schema, base, elements, inherited, required, image_documents=images, document_input=True)
