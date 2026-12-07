from app.function_plan_schema import strict_object


def change_plan_schema():
    text = {"type": "string", "minLength": 1}
    identifier = {"type": "string", "pattern": "^[a-z0-9][a-z0-9_-]{0,63}$"}
    strings = {"type": "array", "items": text, "minItems": 1}
    task = strict_object(
        {
            "id": identifier,
            "title": text,
            "prompt": text,
            "files": strings,
            "depends_on": {"type": "array", "items": identifier},
            "acceptance": strings,
        }
    )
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
    return strict_object(
        {"summary": text, "goals": {"type": "array", "minItems": 1, "items": task}, "checks": {"type": "array", "minItems": 1, "items": check}}
    )
