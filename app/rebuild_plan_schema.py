from app.function_plan_schema import strict_object

rebuild_actions = ["PRESERVE", "REVISE", "REPLACE", "OMIT", "SUPPORT_ONLY", "UNRESOLVED"]
finding_resolutions = ["PRESERVE_ADDITION", "REIMPLEMENT_FUNCTION", "ORIGINAL_DEFECT", "SUPPORT_ONLY", "UNRESOLVED"]


def rebuild_plan_schema():
    text = {"type": "string", "minLength": 1, "maxLength": 1600}
    identifier = {"type": "string", "minLength": 1, "maxLength": 160}
    evidence = {"type": "array", "minItems": 1, "maxItems": 64, "items": identifier}
    action = {
        "action": {"type": "string", "enum": rebuild_actions},
        "reason": text,
        "implementation": text,
        "acceptance": {"type": "array", "minItems": 1, "maxItems": 12, "items": text},
    }
    return strict_object(
        {
            "page_index": {"type": ["integer", "null"], "minimum": 0, "maximum": 511},
            "overview": text,
            "layout": text,
            "improvements": {"type": "array", "minItems": 1, "maxItems": 16, "items": text},
            "groups": {"type": "array", "maxItems": 64, "items": strict_object({"kind": identifier, **action})},
            "overrides": {"type": "array", "maxItems": 1024, "items": strict_object({"id": identifier, **action})},
            "capabilities": {
                "type": "array",
                "maxItems": 600,
                "items": strict_object(
                    {"id": identifier, "method": identifier, "reason": text, "implementation": text, "acceptance": action["acceptance"]}
                ),
            },
            "findings": {
                "type": "array",
                "maxItems": 2048,
                "items": strict_object(
                    {"id": identifier, "resolution": {"type": "string", "enum": finding_resolutions}, "reason": text, "evidence": evidence}
                ),
            },
            "blockers": {
                "type": "array",
                "maxItems": 1024,
                "items": strict_object({"subject": identifier, "reason": text, "next_action": text}),
            },
        }
    )


def rebuild_review_schema():
    text = {"type": "string", "minLength": 1, "maxLength": 1600}
    return strict_object(
        {
            "coverage_complete": {"type": "boolean"},
            "information_preserved": {"type": "boolean"},
            "functions_feasible": {"type": "boolean"},
            "media_sharpness_evidenced": {"type": "boolean"},
            "improvement_explained": {"type": "boolean"},
            "uncertain": {"type": "boolean"},
            "findings": {
                "type": "array",
                "maxItems": 1024,
                "items": strict_object({"subject": text, "reason": text, "next_action": text}),
            },
        }
    )
