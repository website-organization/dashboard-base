from copy import deepcopy
from uuid import uuid4

from app.function_plan_schema import strict_object
from app.website_inspection_schema import inspection_schema

area_phases = {"capture": [0], "mapping": [6], "page_plans": [1], "overall_plan": [5, 1], "implementation": [2, 7]}


def instruction_targets(context, area):
    if context["round"] == 1:
        return {}
    targets = {}
    for phase in area_phases[area]:
        instructions = context["results"].get(str(phase), {}).get("instructions", [])
        if not instructions:
            raise ValueError("Aktuelle Phasenanweisungen fehlen für die Prüfung: " + str(phase))
        for index, instruction in enumerate(instructions, 1):
            targets[f"phase_{phase}_instruction_{index}"] = deepcopy(instruction)
    return targets


def instruction_inspection_schema(targets):
    schema = inspection_schema()
    if targets:
        check = strict_object({"status": {"type": "string", "enum": ["PASSED", "FAILED"]}, "evidence": {"type": "string", "minLength": 1}})
        schema["properties"]["instruction_checks"] = strict_object({key: deepcopy(check) for key in targets})
        schema["required"].append("instruction_checks")
    return schema


def instruction_findings(candidate, targets):
    checks = candidate.get("instruction_checks", {})
    return [
        {
            "id": uuid4().hex,
            "status": "OPEN",
            "problem": "Phasenanweisung nicht korrekt umgesetzt: " + key,
            "evidence": result["evidence"],
            "expected": targets[key]["expected_result"],
        }
        for key, result in checks.items()
        if result["status"] != "PASSED"
    ]
