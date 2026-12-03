import re

from app.agent_clarification import AgentClarification
from app.agent_files import (
    AgentFileError,
    AgentFileLimitError,
    AgentResponseError,
    maximum_file_text_bytes,
    media_extensions,
    scoped_changes,
    text_extensions,
)
from app.agent_line_protocol import line_list_schema, page_response
from app.agent_templates import expand_templates, template_schema
from app.source_text_references import expand_source_text


def file_content_schema():
    return {"type": "string", "maxLength": maximum_file_text_bytes, "pattern": r"^[^\u0000]*$"}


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
        "properties": {path: line_list_schema(required=True) for path in pages},
        "required": list(pages),
        "additionalProperties": False,
    }
    files = {
        **schema["properties"]["files"],
        "items": {
            "type": "object",
            "properties": {"path": path_schema(text=True), "lines": line_list_schema()},
            "required": ["path", "lines"],
            "additionalProperties": False,
        },
    }
    return {
        **schema,
        "properties": {**schema["properties"], "pages": page_schema, "files": files, "templates": template_schema},
        "required": [*schema["required"], "pages", "templates"],
    }


def validated_response(response, slug, portal=False, pages=(), source=None, routes=None, *, independent=False):
    if pages:
        response = expand_templates(response)
        response = page_response(response, pages)
    if not independent:
        response = expand_source_text(response, source, routes)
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


def parse_response(response, slug, portal=False, pages=(), source=None, routes=None, *, independent=False):
    try:
        return validated_response(response, slug, portal, pages, source, routes, independent=independent)
    except AgentFileLimitError:
        raise
    except AgentFileError as error:
        raise AgentResponseError(str(error), error.path) from None
