from copy import deepcopy

from app.function_plan_schema import strict_object
from app.website_inspection_plan import assess_valid_plan
from app.website_inspection_prompts import inspection_plan_instructions, result_instructions
from app.website_inspection_trace import assess_inspection, inspection_update
from app.website_planning_validation import validate_schema


def plan_schema():
    text = {"type": "string", "minLength": 1}
    item = strict_object({"id": text, "label": text, "check": text, "source_ids": {"type": "array", "minItems": 1, "items": text}})
    return strict_object({"elements": {"type": "array", "minItems": 1, "items": item}, "selection_reason": text})


def create_inspection_plan(materials, images, inherited, area):
    result = assess_valid_plan(materials, images, inherited, area, plan_schema(), inspection_plan_instructions(area))
    elements = result["elements"]
    known = {entry["id"] for entry in elements}
    elements.extend(
        {
            "id": entry["id"],
            "label": entry.get("problem") or entry.get("reason") or entry["id"],
            "check": "Übernommenen Hinweis anhand der aktuellen Nachweise einordnen",
            "origin": "INHERITED",
            "source_ids": [],
        }
        for entry in inherited
        if entry["id"] not in known
    )
    identifiers = [entry["id"] for entry in elements]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Prüfliste enthält doppelte Elementkennungen")
    references = {identifier for entry in elements for identifier in entry["source_ids"]}
    if not references or not references <= {entry["id"] for entry in materials["candidates"]}:
        raise ValueError("Die Modellstichprobe muss ausschließlich bekannte Quellen aus der Auswahlübersicht verwenden")
    inspection_update(checked_elements=elements, categories_ready=False, selection_reason=result["selection_reason"])
    return elements, references


def category_schema(schema, elements):
    schema = deepcopy(schema)
    text = {"type": "string", "minLength": 1}
    references = {"type": "array", "minItems": 1, "items": {"type": "string", "enum": [entry["id"] for entry in elements]}}
    note = strict_object({"message": text, "evidence": text, "element_ids": deepcopy(references)})
    finding = schema["properties"]["findings"]["items"]
    finding["properties"]["element_ids"] = deepcopy(references)
    finding["required"].append("element_ids")
    schema["properties"].update(
        interesting={"type": "array", "items": deepcopy(note)},
        notes={"type": "array", "items": deepcopy(note)},
        reviewed_element_ids={"type": "array", "items": text},
    )
    schema["required"].extend(["interesting", "notes", "reviewed_element_ids"])
    resolution = schema["properties"]["resolutions"]["items"]
    resolution["properties"]["classification"] = {"type": "string", "enum": ["ERROR", "INTERESTING", "NOTE", "RESOLVED"]}
    resolution["required"].append("classification")
    resolution["properties"]["element_ids"] = deepcopy(references)
    resolution["required"].append("element_ids")
    return schema


def classified_findings(inherited, resolutions):
    statuses = {"ERROR": "OPEN", "INTERESTING": "DOCUMENTED", "NOTE": "NOTED", "RESOLVED": "RESOLVED"}
    return [
        {
            **entry,
            "status": statuses[resolutions[entry["id"]]["classification"]],
            "resolution_evidence": resolutions[entry["id"]]["evidence"],
            "element_ids": resolutions[entry["id"]]["element_ids"],
        }
        for entry in inherited
    ]


def prepare_inspection_result(result, elements, candidate):
    reviewed = candidate["reviewed_element_ids"]
    known = {entry["id"] for entry in elements}
    inherited = {entry["id"] for entry in elements if entry.get("origin") == "INHERITED"}
    not_checked = set(result.get("not_checked_element_ids", []))
    expected_reviewed = known - not_checked - inherited
    if len(set(reviewed)) != len(reviewed) or not expected_reviewed <= set(reviewed) <= known - not_checked:
        missing, extra = expected_reviewed - set(reviewed), set(reviewed) - (known - not_checked)
        raise ValueError(f"Geprüfte Elemente unvollständig: fehlend={sorted(missing)}, unzulässig={sorted(extra)}")
    assigned = {identifier for key in ("findings", "interesting", "notes") for entry in candidate[key] for identifier in entry["element_ids"]}
    carried = [
        {**entry, "element_ids": [identifier for identifier in entry["element_ids"] if identifier not in assigned]}
        for entry in result["findings"]
        if entry.get("status") in {"DOCUMENTED", "RESOLVED", "NOTED"}
    ]
    carried = [entry for entry in carried if entry["element_ids"]]
    result.update(
        checked_elements=elements,
        errors=[entry for entry in result["findings"] if entry.get("status", "OPEN") == "OPEN"],
        interesting=[*candidate["interesting"], *[entry for entry in carried if entry.get("status") == "DOCUMENTED"]],
        notes=[*candidate["notes"], *[entry for entry in carried if entry.get("status") in {"RESOLVED", "NOTED"}]],
        categories_ready=True,
    )
    result["status"] = "FAILED" if result["errors"] else "BLOCKED" if result.get("execution_errors") else "PASSED"
    if any(entry["status"] != "PASSED" for entry in result.get("instruction_checks", {}).values()) and not result["errors"]:
        raise ValueError("Eine fehlgeschlagene Korrekturanweisung benötigt einen tatsächlich belegten Fehler")
    assigned = [identifier for key in ("errors", "interesting", "notes") for entry in result[key] for identifier in entry["element_ids"]]
    if len(set(assigned)) != len(assigned) or set(assigned) != {entry["id"] for entry in elements}:
        raise ValueError("Fehler, Interessant und Notizen müssen die vollständige Prüfliste genau einmal abdecken")
    return result


def summarize_inspection_result(result):
    visible = (
        "checked_elements",
        "errors",
        "interesting",
        "notes",
        "categories_ready",
        "execution_errors",
        "inherited_phase_errors",
        "not_checked_pages",
        "evaluation_incomplete",
    )
    inspection_update(**{key: result[key] for key in visible if key in result})
    schema = strict_object({"evidence": {"type": "string", "minLength": 1}})
    summary = assess_inspection(
        {
            "inspection_stage": "RESULT",
            "instructions": result_instructions,
            "result": {key: result[key] for key in ("status", *visible) if key in result},
        },
        schema,
        document_input=True,
    )
    validate_schema(summary, schema)
    result["evidence"] = summary["evidence"]
    return result


def complete_inspection_result(result, elements, candidate):
    return summarize_inspection_result(prepare_inspection_result(result, elements, candidate))
