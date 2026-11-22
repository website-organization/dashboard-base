import json
import re

from app.assessment_document_bundle import document_json

data_open = "const data = [\n"
data_close = '\n].join("");'
literal_line = re.compile(r"""  (["'])(.*)\1,$""")
escaped_character = re.compile(r"""\\("|'|\\|/|[bfnrt]|u[0-9a-fA-F]{4})|([^\\])""")


def module_string_content(raw):
    pieces = []
    remaining = 0
    for match in escaped_character.finditer(raw):
        start, end = match.span()
        if remaining != start:
            return None
        remaining = end
        escape, character = match.groups()
        if escape is None:
            pieces.append(character)
        elif escape == "'":
            pieces.append("'")
        else:
            pieces.append(json.loads('"' + "\\" + escape + '"'))
    return "".join(pieces) if remaining == len(raw) else None


def module_string_literal(text, quote):
    if quote == '"':
        return json.dumps(text, ensure_ascii=False)
    values = {'"': '"', "'": "\\'"}
    escaped = (values[character] if character in values else json.dumps(character, ensure_ascii=False)[1:-1] for character in text)
    return "'" + "".join(escaped) + "'"


def expanded_map_json_module(row):
    data = row["generated_json_block"]
    payload = json.dumps(data["value"], ensure_ascii=False, separators=(",", ":"), allow_nan=False, sort_keys=True)
    lines, first = [], 0
    for length, quote in zip(data["lengths"], data["quotes"], strict=True):
        lines.append("  " + module_string_literal(payload[first : first + length], quote) + ",")
        first += length
    if first != len(payload):
        raise ValueError("Kartenmodul benötigt sämtliche ursprünglichen JSON-Fragmente")
    return data["before"] + data_open + "\n".join(lines) + data_close + data["after"]


def compact_map_json_module(row):
    content = row.get("content")
    if not isinstance(content, str) or content.count(data_open) != 1:
        return row
    before, _, rest = content.partition(data_open)
    values, complete, after = rest.partition(data_close)
    if not complete:
        return row
    strings = []
    for line in values.split("\n"):
        match = literal_line.fullmatch(line)
        if not match or (text := module_string_content(match[2])) is None:
            return row
        strings.append((text, match[1]))
    payload = "".join(text for text, _ in strings)
    try:
        value = json.loads(payload)
    except (ValueError, RecursionError):
        return row
    compact = {key: value for key, value in row.items() if key != "content"}
    compact["generated_json_block"] = {
        "before": before,
        "value": value,
        "lengths": [len(text) for text, _ in strings],
        "quotes": "".join(quote for _, quote in strings),
        "after": after,
    }
    try:
        rebuilt = expanded_map_json_module(compact)
    except (ValueError, RecursionError):
        return row
    if rebuilt != content or len(document_json(compact)) >= len(document_json(row)):
        return row
    return compact


def compact_prepared_map_sources(materials):
    prefixes = tuple(entry["prefix"] + "/" for entry in materials.get("location_collections", []))
    modules = materials.get("module_sources", [])
    if not prefixes or not modules:
        return materials
    compact = [compact_map_json_module(row) if row["path"].startswith(prefixes) else row for row in modules]
    if compact == modules:
        return materials
    return {
        **materials,
        "module_sources": compact,
        "map_json_block_format": (
            "generated_json_block enthält den vollständigen ursprünglichen Inhalt eines generierten Kartenmoduls. Lies before und after "
            "als unveränderten TS-Code und value als vollständige JSON-Nutzlast dazwischen. Eine Zeichenkette ist ein Originalfragment "
            "für importierte d0/d1/...-Blöcke. lengths und quotes speichern Original-Trennstellen und Anführungszeichen. "
            "JSON mit unveränderten nicht-ASCII-Zeichen und alphabetischen Schlüsseln ohne zusätzliche Trennleerzeichen serialisieren. "
            "Teile es nach lengths in Zeilen, kodiere jede als Zeichenkette mit dem jeweiligen Zeichen in quotes und setze sie in "
            "const data = [...] mit Einrückung, Komma am Zeilenende und abschließendem join mit leerer Zeichenkette. "
            "Die vollständigen Modulbytes ergeben exakt die angegebene Prüfsumme."
        ),
    }
