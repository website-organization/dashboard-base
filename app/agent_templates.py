import re

from app.agent_files import AgentFileError, AgentFileLimitError, maximum_file_lines, website_text
from app.agent_line_protocol import line_list_schema, line_text

template_schema = {
    "type": "array",
    "maxItems": 12,
    "items": {
        "type": "object",
        "properties": {"name": {"type": "string", "pattern": "^[a-z0-9-]{1,40}$"}, "lines": line_list_schema(required=True)},
        "required": ["name", "lines"],
        "additionalProperties": False,
    },
}
template_marker = re.compile(r"\s*\{\{include:([a-z0-9-]{1,40})\}\}\s*")


def expand_templates(response):
    if not isinstance(response, dict) or "templates" not in response:
        return response
    entries = response["templates"]
    if not isinstance(entries, list) or len(entries) > 12:
        raise AgentFileError("Höchstens zwölf begrenzte HTML-Vorlagen erforderlich")
    templates, total = {}, 0
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"name", "lines"}:
            raise AgentFileError("HTML-Vorlage benötigt Namen und einzelne Textzeilen")
        name = entry["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9-]{1,40}", name) or name in templates:
            raise AgentFileError("Eindeutiger begrenzter HTML-Vorlagenname erforderlich")
        text = line_text(entry["lines"], "index.html")
        if not text.strip() or "{{include:" in text:
            raise AgentFileError("HTML-Vorlagen dürfen weder leer noch verschachtelt sein")
        total += len(website_text(text))
        if total > 128 * 1024:
            raise AgentFileError("HTML-Vorlagen überschreiten die Antwortgrenze")
        templates[name] = entry["lines"]

    def expanded(lines, path):
        line_text(lines, path)
        result, actual = [], {"lines": 0, "bytes": 0, "longest_line": 0}
        for line in lines:
            marker = template_marker.fullmatch(line)
            if marker:
                name = marker[1]
                if name not in templates:
                    raise AgentFileError("Referenzierte HTML-Vorlage fehlt", path)
                expanded = templates[name]
            elif "{{include:" in line:
                raise AgentFileError("HTML-Vorlagenverweis muss eine eigene vollständige Zeile belegen", path)
            else:
                expanded = [line]
            actual["lines"] += len(expanded)
            actual["bytes"] += sum(len(value.encode()) + 1 for value in expanded)
            actual["longest_line"] = max(actual["longest_line"], max(map(len, expanded), default=0))
            if actual["lines"] <= maximum_file_lines:
                result.extend(expanded)
        if actual["lines"] > maximum_file_lines:
            raise AgentFileLimitError(path, actual)
        website_text(line_text(result, path))
        return result

    values = response.get("pages")
    files = response.get("files")
    if not isinstance(values, dict) or not isinstance(files, list):
        raise AgentFileError("HTML-Vorlagen gehören zu einem vollständigen Erstellungsabschnitt")
    generated = []
    for entry in files:
        if not isinstance(entry, dict) or set(entry) != {"path", "lines"}:
            raise AgentFileError("Zusätzliche Dateien benötigen Pfad und einzelne Textzeilen")
        generated.append({**entry, "lines": expanded(entry["lines"], entry["path"])})
    return {
        **{key: value for key, value in response.items() if key != "templates"},
        "pages": {path: expanded(lines, path) for path, lines in values.items()},
        "files": generated,
    }
