import re

from app.agent_clarification import AgentClarification
from app.agent_files import (
    AgentFileError,
    AgentFileLimitError,
    AgentResponseError,
    maximum_file_lines,
    maximum_line_characters,
    media_extensions,
    scoped_changes,
    text_extensions,
)


def file_content_schema(required=False):
    line = rf"[^\r\n]{{0,{maximum_line_characters}}}"
    result = {
        "type": "string",
        "maxLength": maximum_file_lines * (maximum_line_characters + 2),
        "pattern": rf"^(?:{line}\r?\n){{0,{maximum_file_lines - 1}}}{line}(?:\r?\n)?$",
    }
    return {**result, **({"minLength": 1} if required else {})}


def path_schema(text=False, media=False):
    suffixes = [re.escape(extension) for extension in sorted(text_extensions)] if text else []
    if media:
        suffixes.extend(
            "".join(f"[{letter}{letter.upper()}]" if letter.isalpha() else re.escape(letter) for letter in extension)
            for extension in sorted(media_extensions)
        )
    return {"type": "string", "minLength": 1, "maxLength": 150, "pattern": f"({'|'.join(suffixes)})$"}


change_schema = {
    "type": "object",
    "properties": {
        "files": {
            "type": "array",
            "maxItems": 200,
            "items": {
                "type": "object",
                "properties": {"path": path_schema(text=True), "content": file_content_schema()},
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
        "delete": {"type": "array", "maxItems": 200, "items": path_schema(text=True, media=True)},
        "media": {
            "type": "array",
            "maxItems": 200,
            "items": {
                "type": "object",
                "properties": {"path": path_schema(media=True), "url": {"type": "string"}},
                "required": ["path", "url"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["files", "delete", "media"],
    "additionalProperties": False,
}


def response_schema(portal=False, pages=()):
    schema = (
        {
            **change_schema,
            "properties": {**change_schema["properties"], "question": {"type": ["string", "null"], "maxLength": 300}},
            "required": [*change_schema["required"], "question"],
        }
        if portal
        else change_schema
    )
    if not pages:
        return schema
    page_schema = {
        "type": "object",
        "properties": {path: file_content_schema(required=True) for path in pages},
        "required": list(pages),
        "additionalProperties": False,
    }
    return {**schema, "properties": {**schema["properties"], "pages": page_schema}, "required": [*schema["required"], "pages"]}


def page_response(response, pages):
    values = response.get("pages") if isinstance(response, dict) else None
    if not isinstance(values, dict) or set(values) != set(pages):
        raise AgentFileError("Alle HTML-Pflichtseiten des aktuellen Abschnitts sind erforderlich")
    for path in pages:
        if not isinstance(values[path], str) or not values[path].strip():
            raise AgentFileError("HTML-Pflichtseite des aktuellen Abschnitts fehlt", path)
    if not isinstance(response.get("files"), list):
        raise AgentFileError("Zusätzliche Website-Dateiliste erforderlich")
    result = {key: value for key, value in response.items() if key != "pages"}
    result["files"] = [{"path": path, "content": values[path]} for path in pages] + response["files"]
    return result


def validated_response(response, slug, portal=False, pages=()):
    if pages:
        response = page_response(response, pages)
    if not portal:
        return scoped_changes(response, slug)
    if not isinstance(response, dict) or set(response) != {"files", "delete", "media", "question"}:
        raise AgentFileError("Die strukturierte Portalantwort ist unvollständig")
    question = response["question"]
    if question is not None:
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 300 or any(ord(character) < 32 for character in question):
            raise AgentFileError("Eine einzelne kurze Rückfrage ist erforderlich")
        if any(response[name] != [] for name in ("files", "delete", "media")):
            raise AgentFileError("Eine Rückfrage darf keine unbestätigten Dateiänderungen enthalten")
        raise AgentClarification(question.strip())
    return scoped_changes({name: value for name, value in response.items() if name != "question"}, slug)


def parse_response(response, slug, portal=False, pages=()):
    try:
        return validated_response(response, slug, portal, pages)
    except AgentFileLimitError:
        raise
    except AgentFileError as error:
        raise AgentResponseError(str(error), error.path) from None
