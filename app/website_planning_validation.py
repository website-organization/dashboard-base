import re

from app.agent_files import website_path


def validate_schema(value, schema, location="Plan"):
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
            validate_schema(value[key], child, location + "." + key)
    elif isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 2147483647):
            raise ValueError(location + ": ungültige Anzahl Einträge")
        for index, child in enumerate(value):
            validate_schema(child, schema["items"], location + "." + str(index))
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


def validate_design(value):
    pages = indexed_records(value["pages"])
    if "__global__" in pages:
        raise ValueError("Die Kennung des Gesamtplans darf keiner Zielseite zugeordnet werden")
    paths = [page["path"] for page in pages.values()]
    if len(set(paths)) != len(paths) or "index.html" not in paths:
        raise ValueError("Design benötigt eindeutige Zielseiten und eine Startseite")
    for page in pages.values():
        path = page["path"]
        if website_path(path) != path or not path.endswith(".html") or "?" in path or "#" in path:
            raise ValueError("Design benötigt relative HTML-Seitenpfade")
        if not set(page["links"]) <= pages.keys() or len(set(page["links"])) != len(page["links"]):
            raise ValueError("Design verweist auf fehlende oder doppelte Zielseiten")
    reachable, pending = set(), [next(page["id"] for page in pages.values() if page["path"] == "index.html")]
    while pending:
        key = pending.pop()
        if key not in reachable:
            reachable.add(key)
            pending.extend(pages[key]["links"])
    if reachable != pages.keys():
        raise ValueError("Alle geplanten Seiten müssen von der Startseite erreichbar sein")
    return value


def validate_mapping(value, items):
    elements = indexed_records(value["elements"])
    if set(elements) != {item["id"] for item in items}:
        raise ValueError("Mapping benötigt den Verbleib jeder Originalposition genau einmal")
    originals = {item["id"]: item for item in items}
    for element in elements.values():
        if (originals[element["id"]]["kind"] == "FINDING") != bool(element["original_finding_resolution"]):
            raise ValueError("Jeder Originalbefund benötigt seine ausdrückliche Bewertung im Mapping")
        treatment, placements = element["treatment"], element["placements"]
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
