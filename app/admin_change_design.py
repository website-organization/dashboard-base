from app.admin_change_inventory import change_media_inventory
from app.admin_change_trace import save_change
from app.function_plan_schema import strict_object
from app.website_planning_validation import validate_schema
from app.website_project_agents import project_agent_instructions


def design_change_schema():
    text = {"type": "string", "minLength": 1}
    change = strict_object(
        {name: text for name in ("area", "existing_components", "layout", "typography", "colors", "spacing", "desktop", "mobile", "media")}
    )
    return strict_object(
        {
            "summary": text,
            "existing_style": text,
            "changes": {"type": "array", "items": change},
            "media_direction": text,
            "self_review": {"type": "array", "minItems": 1, "items": text},
        }
    )


def design_admin_change(progress, workspace, assess):
    prompt = {
        "instructions": project_agent_instructions(workspace, 5),
        "admin_instruction": progress.brief["requested_changes"],
        "website_code": [{"path": name, "content": content.decode()} for name, content in workspace.files(text_only=True).items()],
        "media_inventory": change_media_inventory(workspace),
    }
    before = workspace.fingerprint()
    design = assess(progress, workspace, 5, prompt, design_change_schema())
    validate_schema(design, design_change_schema())
    if before != workspace.fingerprint():
        raise ValueError("Die reine Textdesignphase hat Website-Dateien verändert")
    save_change(progress, design=design)
    return design
