from app.function_plan_schema import strict_object

inspection_areas = {
    "capture": "Vollständigkeit der Erfassung",
    "mapping": "Vollständigkeit des Mappings",
    "page_plans": "Übernahme der Funktionen in die Seitenpläne",
    "overall_plan": "Vollständigkeit des Gesamtplans",
    "implementation": "Umsetzung der Seitenpläne in der Vorschau",
}
correction_phases = {"capture": 0, "design": 5, "mapping": 6, "page_plans": 1, "implementation": 2, "technical": 7, "inspection": 4, "correction": 8}


def correction_schema():
    instruction = strict_object(
        {
            "problem": {"type": "string", "minLength": 1},
            "change": {"type": "string", "minLength": 1},
            "expected_result": {"type": "string", "minLength": 1},
            "context": {"type": "string", "minLength": 1},
            "finding_ids": {"type": "array", "items": {"type": "string"}},
        }
    )
    return strict_object(
        {
            "instructions": strict_object(
                {str(phase): {"type": "array", "minItems": 1, "items": instruction} for phase in correction_phases.values()}
            ),
            "areas": strict_object(
                {
                    area: strict_object(
                        {
                            "required": {"type": "boolean"},
                            "phases": {"type": "array", "items": {"type": "integer", "enum": list(correction_phases.values())}},
                        }
                    )
                    for area in inspection_areas
                }
            ),
        }
    )
