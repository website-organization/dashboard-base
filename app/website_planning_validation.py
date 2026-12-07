import re

from app.website_design_validation import validate_design as validate_design


def validate_schema(value, schema, location="Plan", _root=None):
    root = schema if _root is None else _root
    if "$ref" in schema:
        reference = schema["$ref"]
        definitions = root.get("$defs", {})
        if not reference.startswith("#/$defs/") or reference[8:] not in definitions:
            raise ValueError(location + ": ungültige lokale Schemareferenz")
        return validate_schema(value, definitions[reference[8:]], location, root)
    if "anyOf" in schema:
        errors = []
        for variant in schema["anyOf"]:
            try:
                return validate_schema(value, variant, location, root)
            except ValueError as error:
                errors.append(str(error))
        raise ValueError(location + ": keine gültige Kombination der Mappingentscheidungen · " + " | ".join(dict.fromkeys(errors)))
    kinds = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}
    expected = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
    if not any(type(value) is kinds[kind] for kind in expected):
        raise ValueError(location + ": ungültiger Datentyp")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(location + ": unbekannte Entscheidung")
    if isinstance(value, dict):
        if set(value) != set(schema["properties"]):
            raise ValueError(location + ": fehlende oder fremde Felder")
        for key, child in schema["properties"].items():
            validate_schema(value[key], child, location + "." + key, root)
    elif isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 2147483647):
            raise ValueError(location + ": ungültige Anzahl Einträge")
        for index, child in enumerate(value):
            validate_schema(child, schema["items"], location + "." + str(index), root)
    elif isinstance(value, str):
        if "\x00" in value or len(value.strip()) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", 262144):
            raise ValueError(location + ": leerer oder ungültiger Text")
        if "pattern" in schema and re.fullmatch(schema["pattern"], value) is None:
            raise ValueError(location + ": ungültiges Textformat")
    elif type(value) is int and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        raise ValueError(location + ": ungültiger Zahlenbereich")
    return value


def indexed_records(values, key="id"):
    records = {value[key]: value for value in values}
    if len(records) != len(values):
        raise ValueError("Plan enthält doppelte Kennungen")
    return records


def validate_mapping(value, items):
    elements = indexed_records(value["elements"])
    if set(elements) != {item["id"] for item in items}:
        raise ValueError("Mapping benötigt den Verbleib jeder Originalposition genau einmal")
    originals = {item["id"]: item for item in items}
    for element in elements.values():
        if (originals[element["id"]]["kind"] == "FINDING") != bool(element["original_finding_resolution"]):
            message = "FINDING benötigt eine Befundbewertung" if originals[element["id"]]["kind"] == "FINDING" else "Befundbewertung muss null sein"
            raise ValueError(element["id"] + ": " + message)
        treatment, placements = element["treatment"], element["placements"]
        work = element.get("media_work")
        target = element.get("execution_target")
        if treatment in {"PRESERVE", "DISCARD"} and target is not None:
            raise ValueError(element["id"] + ": Unveränderte oder verworfene Positionen benötigen keinen Änderungsauftrag")
        if treatment in {"IMPROVE", "REPLACE"} and target not in {"IMPLEMENTATION", "MEDIA_PREPARATION"}:
            raise ValueError(element["id"] + ": Änderung benötigt eine eindeutige Zuständigkeit für Umsetzung oder Medienaufbereitung")
        if (target == "MEDIA_PREPARATION") != bool(work):
            raise ValueError(element["id"] + ": Bildbearbeitungsauftrag und zuständige Phase widersprechen sich")
        if work and (treatment not in {"IMPROVE", "REPLACE"} or originals[element["id"]]["kind"] not in {"MEDIA", "RENDERED_MEDIA", "ELEMENT"}):
            raise ValueError("Bildbearbeitungsauftrag benötigt eine tatsächliche Medienposition mit IMPROVE oder REPLACE")
        if work and (work["action"] == "REPLACE") != (treatment == "REPLACE"):
            raise ValueError("Medienauftrag und Mappingbehandlung widersprechen sich")
        if treatment == "DISCARD":
            if element["necessity"] != "UNNECESSARY" or placements:
                raise ValueError("Nur nachweislich entbehrliche Elemente dürfen ohne Ziel verworfen werden")
        elif not placements:
            raise ValueError("Übernommene Originalelemente benötigen eine Zielseite")
        if len({(place["page_id"], place["location"]) for place in placements}) != len(placements):
            raise ValueError("Mapping enthält doppelte Einsatzorte derselben Originalposition")
        if treatment == "IMPROVE" and any(not (placement["improvement"] or "").strip() for placement in placements):
            raise ValueError("Verbesserung benötigt eine konkrete Maßnahme an jedem Einsatzort")
        if treatment == "REPLACE" and not (element["replacement"] or "").strip():
            raise ValueError("Ersetzung benötigt eine konkrete mindestens gleichwertige Lösung")
    return value


def validate_page_plan(value, elements, function_ids):
    sections = indexed_records(value["sections"])
    assigned = {element["id"] for element in elements}
    actual = {identifier for section in sections.values() for identifier in section["element_ids"]}
    if assigned != actual:
        raise ValueError("Seitenplan verändert die verbindliche Elementzuordnung")
    functions = indexed_records(value["functions"])
    if not functions.keys() <= set(function_ids):
        raise ValueError("Seitenplan erfindet nicht zugeordnete Funktionen")
    for function in functions.values():
        if function["section_id"] not in sections:
            raise ValueError("Funktion benötigt einen Verweis auf eine konkrete Stelle im Seitenplan")
    return value
