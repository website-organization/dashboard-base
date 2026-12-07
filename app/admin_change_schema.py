from app.admin_change_media_plan import media_change_schema
from app.function_plan_schema import strict_object


def change_plan_schema(enhanced=False):
    text = {"type": "string", "minLength": 1}
    identifier = {"type": "string", "pattern": "^[a-z0-9][a-z0-9_-]{0,63}$"}
    strings = {"type": "array", "items": text, "minItems": 1}
    task_fields = {
        "id": identifier,
        "title": text,
        "prompt": text,
        "files": strings,
        "depends_on": {"type": "array", "items": identifier},
        "acceptance": strings,
    }
    if enhanced:
        task_fields["media_ids"] = {"type": "array", "items": identifier}
    task = strict_object(task_fields)
    check = strict_object(
        {
            "id": identifier,
            "title": text,
            "kind": {"type": "string", "enum": ["BROWSER", "TECHNICAL"]},
            "path": text,
            "task_ids": strings,
            "check": text,
        }
    )
    fields = {"summary": text, "goals": {"type": "array", "minItems": 1, "items": task}, "checks": {"type": "array", "minItems": 1, "items": check}}
    if enhanced:
        fields["media_goals"] = {"type": "array", "items": strict_object(media_change_schema())}
    return strict_object(fields)
