from app.website_inspection_trace import assess_inspection
from app.website_planning_validation import validate_schema


def validate_plan_selection(result, schema, materials, area):
    validate_schema(result, schema)
    known = {entry["id"] for entry in materials["candidates"]}
    identifiers = [entry["id"] for entry in result["elements"]]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Prüfliste enthält doppelte Elementkennungen")
    unknown = {source for entry in result["elements"] for source in entry["source_ids"] if source not in known}
    if unknown:
        raise ValueError("Unbekannte source_ids im Prüfbereich " + area + ": " + ", ".join(sorted(unknown)))
    if area == "mapping":
        unknown = set(identifiers) - known
        if unknown:
            raise ValueError("Mapping-Prüfliste benötigt exakte Katalogkennungen als id: " + ", ".join(sorted(unknown)))
    return result


def assess_valid_plan(materials, images, inherited, area, schema, instructions):
    prompt = {
        "inspection_stage": "PLAN",
        "area": area,
        "instructions": instructions,
        "context": materials,
        "inherited": inherited,
        "required_image_inspection": bool(images),
    }
    for attempt in range(3):
        result = assess_inspection(prompt, schema, image_documents=images, document_input=True)
        try:
            return validate_plan_selection(result, schema, materials, area)
        except ValueError as error:
            if attempt == 2:
                raise
            prompt = {
                **prompt,
                "previous_plan": result,
                "validation_error": str(error),
                "repair_instructions": "Korrigiere ausschließlich die Prüfliste für diesen Prüfbereich anhand der bekannten Kandidaten. "
                "Liefere die vollständige gültige Liste erneut. Die Prüfliste ist noch nicht veröffentlicht.",
            }
