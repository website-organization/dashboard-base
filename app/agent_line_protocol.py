from app.agent_files import AgentFileError, maximum_file_lines, maximum_line_characters


def line_list_schema(required=False):
    result = {
        "type": "array",
        "items": {"type": "string", "maxLength": maximum_line_characters, "pattern": r"^[^\r\n]*$"},
        "maxItems": maximum_file_lines,
    }
    return {**result, **({"minItems": 1} if required else {})}


def line_text(lines, path):
    if not isinstance(lines, list) or any(not isinstance(line, str) or "\n" in line or "\r" in line for line in lines):
        raise AgentFileError("Einzelne Textzeilen ohne eingebettete Zeilenumbrüche erforderlich", path)
    return "\n".join(lines) + ("\n" if lines else "")


def page_response(response, pages):
    values = response.get("pages") if isinstance(response, dict) else None
    if not isinstance(values, dict) or set(values) != set(pages):
        raise AgentFileError("Alle HTML-Pflichtseiten des aktuellen Abschnitts sind erforderlich")
    generated = []
    for path in pages:
        content = line_text(values[path], path)
        if not content.strip():
            raise AgentFileError("HTML-Pflichtseite des aktuellen Abschnitts fehlt", path)
        generated.append({"path": path, "content": content})
    if not isinstance(response.get("files"), list):
        raise AgentFileError("Zusätzliche Website-Dateiliste erforderlich")
    for entry in response["files"]:
        if not isinstance(entry, dict) or set(entry) != {"path", "lines"}:
            raise AgentFileError("Zusätzliche Dateien mit Pfad und Zeilenliste erforderlich")
        generated.append({"path": entry["path"], "content": line_text(entry["lines"], entry["path"])})
    return {**{key: value for key, value in response.items() if key != "pages"}, "files": generated}
