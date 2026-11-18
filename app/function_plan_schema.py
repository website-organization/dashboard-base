from app.function_case_protocol import step_kinds


def strict_object(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def function_plan_schema():
    step = strict_object(
        {
            "kind": {"type": "string", "enum": sorted(step_kinds)},
            "selector": {"type": "string", "maxLength": 500},
            "value": {"type": "string", "maxLength": 8000},
            "attribute": {"type": "string", "maxLength": 100},
        }
    )
    case = strict_object(
        {
            "id": {"type": "string", "pattern": "^[a-z0-9][a-z0-9_-]{0,63}$"},
            "path": {"type": "string", "maxLength": 150},
            "description": {"type": "string", "minLength": 1, "maxLength": 1000},
            "steps": {"type": "array", "minItems": 3, "maxItems": 48, "items": step},
        }
    )
    capability = strict_object(
        {
            "id": {"type": "string", "maxLength": 100},
            "status": {"type": "string", "enum": ["CASES_REQUIRED", "SUPPORT_ONLY", "UNSUPPORTED"]},
            "reason": {"type": "string", "minLength": 1, "maxLength": 2000},
            "case_ids": {"type": "array", "maxItems": 128, "items": {"type": "string", "maxLength": 64}},
        }
    )
    return strict_object(
        {
            "capabilities": {"type": "array", "maxItems": 600, "items": capability},
            "cases": {"type": "array", "maxItems": 128, "items": case},
        }
    )
