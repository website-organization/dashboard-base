from app.function_plan_schema import strict_object


def inspection_schema():
    text = {"type": "string", "minLength": 1}
    finding = strict_object({"problem": text, "evidence": text, "expected": text})
    resolution = strict_object({"id": text, "resolved": {"type": "boolean"}, "evidence": text})
    return strict_object(
        {
            "status": {"type": "string", "enum": ["PASSED", "FAILED"]},
            "evidence": text,
            "findings": {"type": "array", "items": finding},
            "resolutions": {"type": "array", "items": resolution},
        }
    )
