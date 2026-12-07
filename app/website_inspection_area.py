from app.website_inspection_materials import inspection_sample_materials
from app.website_inspection_prompts import category_instructions
from app.website_inspection_response import assess_classified_inspection
from app.website_inspection_stages import (
    category_schema,
    create_inspection_plan,
)
from app.website_instruction_inspection import instruction_inspection_schema, instruction_targets
from app.website_project_agents import phase_rule_section

inspection_instructions = phase_rule_section(4, "PRUEFUNG")


def inspect_current_area(context, area, label, inherited, build_id):
    originals = inherited
    documented = [finding for finding in inherited if finding.get("status") == "DOCUMENTED"]
    reconciled = [finding for finding in inherited if finding.get("status") == "RESOLVED" and finding.get("classification") == "CAPTURE_RECONCILED"]
    inherited = [finding for finding in inherited if finding not in documented and finding not in reconciled]
    materials, images = inspection_sample_materials(context, area, build_id)
    elements, references = create_inspection_plan(materials, images, originals, area)
    materials, images = inspection_sample_materials(context, area, build_id, references)
    targets = instruction_targets(materials, area)
    schema = category_schema(instruction_inspection_schema(targets), elements)
    prompt = {
        "inspection_stage": "CHECK",
        "instructions": inspection_instructions + category_instructions,
        "area": label,
        "context": materials,
        "elements": elements,
        "inherited": inherited,
        "documented_original_failures": documented,
        "reconciled_capture_findings": reconciled,
        "required_instruction_checks": targets,
        "required_image_inspection": bool(images),
    }
    base = {
        "findings": [{**entry, "element_ids": [entry["id"]]} for entry in [*documented, *reconciled]],
        "sample": materials["sample"],
    }
    return assess_classified_inspection(prompt, schema, base, elements, inherited, document_input=True, image_documents=images)
