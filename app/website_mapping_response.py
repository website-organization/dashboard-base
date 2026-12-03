import json
from collections import Counter
from copy import deepcopy

from app.function_plan_schema import strict_object
from app.website_mapping_findings import mapping_finding_schema
from app.website_planning_schema import mapping_schema


def mapping_element_schema(element, finding):
    properties = deepcopy(element["properties"])
    properties.pop("id")
    resolution = properties["original_finding_resolution"]
    properties["original_finding_resolution"] = (
        {"type": "string", "enum": [value for value in resolution["enum"] if value is not None]} if finding else {"type": "null"}
    )
    variants = []
    for treatment in ("PRESERVE", "IMPROVE", "REPLACE", "DISCARD"):
        fields = deepcopy(properties)
        fields["treatment"]["enum"] = [treatment]
        if treatment == "DISCARD":
            fields["necessity"]["enum"] = ["UNNECESSARY"]
            fields["placements"]["maxItems"] = 0
        else:
            fields["placements"]["minItems"] = 1
        if treatment == "IMPROVE":
            fields["placements"]["items"]["properties"]["improvement"] = {"type": "string", "minLength": 1}
        if treatment == "REPLACE":
            fields["replacement"] = {"type": "string", "minLength": 1}
        variants.append(strict_object(fields))
    return {"anyOf": variants}


def mapping_batch_schema(items, page_ids, known_findings=()):
    item_ids = [item["id"] for item in items]
    if len(set(item_ids)) != len(item_ids):
        raise ValueError("Mappingeingabe enthält doppelte Katalogkennungen")
    schema = mapping_schema(item_ids, page_ids)
    element = schema["properties"]["elements"]["items"]
    definitions, entries = {}, {}
    for item in items:
        finding = item["kind"] == "FINDING"
        name = "mapping_finding" if finding else "mapping_element"
        if name not in definitions:
            definitions[name] = mapping_element_schema(element, finding)
        entries[item["id"]] = {"$ref": "#/$defs/" + name}
    schema["$defs"] = definitions
    schema["properties"]["elements"] = strict_object(entries)
    schema["properties"]["corrections"]["maxItems"] = 0
    schema["properties"]["findings"]["items"] = mapping_finding_schema(item_ids, page_ids, known_findings)
    return schema


def mapping_response_diagnostic(raw, expected, error):
    actual, duplicates, coverage = [], [], False
    repeated = []

    def object_pairs(pairs):
        repeated.extend(key for key, count in Counter(key for key, _ in pairs).items() if count > 1)
        return dict(pairs)

    try:
        response = json.loads(raw, object_pairs_hook=object_pairs) if raw is not None else None
        elements = response.get("elements") if isinstance(response, dict) else None
        if isinstance(elements, dict):
            actual, coverage = list(elements), True
        elif isinstance(elements, list):
            actual = [entry["id"] for entry in elements if isinstance(entry, dict) and isinstance(entry.get("id"), str)]
            coverage = True
        duplicates = sorted({key for key, count in Counter(actual).items() if count > 1} | set(repeated))
    except (ValueError, TypeError):
        pass
    missing = sorted(set(expected) - set(actual)) if coverage else []
    unexpected = sorted(set(actual) - set(expected)) if coverage else []
    errors = [str(error)]
    for label, values in (("Fehlende Kennungen", missing), ("Fremde Kennungen", unexpected), ("Doppelte Kennungen oder JSON-Felder", duplicates)):
        if values:
            errors.append(label + ": " + ", ".join(values))
    return {
        "expected_ids": list(expected),
        "missing_ids": missing,
        "unexpected_ids": unexpected,
        "duplicate_ids": duplicates,
        "coverage_available": coverage,
        "errors": errors,
        "raw_response": raw,
    }
